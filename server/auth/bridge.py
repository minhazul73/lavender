"""
Native Linux PAM Authentication & Execution Engine.
Directly interfaces with Linux PAM (/lib/security / pam_unix) and local systemd sessions.
Eliminates any need for OpenSSH daemon or network loopback sockets.
"""
import asyncio
import logging
import os
import pwd
import subprocess

from server.core.config import PAM_SERVICE
from server.utils.passwd import get_user_groups

logger = logging.getLogger(__name__)


class AuthError(Exception):
    """Raised when Linux credentials fail authentication."""
    pass


def get_local_user_info(username: str) -> dict:
    """Look up local user details via pwd and grp."""
    try:
        pw = pwd.getpwnam(username)
    except KeyError:
        raise AuthError(f"User '{username}' does not exist on this system.")

    groups = get_user_groups(username, pw.pw_gid)

    return {
        "uid": pw.pw_uid,
        "gid": pw.pw_gid,
        "groups": groups,
        "home": pw.pw_dir,
        "shell": pw.pw_shell,
    }


def verify_linux_credentials(username: str, password: str) -> bool:
    """
    Verify user credentials directly on the Linux host.
    Checks:
    1. Direct shadow verification (if readable / shadow group)
    2. PAM authentication (login, base-auth, other, system-auth)
    3. Sudo validation (sudo -k followed by sudo -S -p '' -v)
    4. Doas validation (common on Alpine / postmarketOS)
    """
    if not password:
        return False

    # 1. Direct shadow verification (if available; spwd/crypt removed in Python 3.13)
    try:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            import crypt
            import spwd

        sp = spwd.getspnam(username)
        if sp and sp.sp_pwdp:
            if crypt.crypt(password, sp.sp_pwdp) == sp.sp_pwdp:
                logger.info("Direct shadow authentication successful for user %s", username)
                return True
    except (ImportError, ModuleNotFoundError):
        logger.debug("Direct shadow auth unavailable: spwd/crypt not present in this Python environment")
    except Exception as exc:
        logger.debug("Direct shadow auth unavailable: %s", exc)

    # 2. PAM authentication
    try:
        import pam
        p = pam.pam()
        candidate_services = [PAM_SERVICE, "base-auth", "login", "other", "common-auth", "system-auth", "sudo"]
        seen = set()
        for s in candidate_services:
            if s in seen:
                continue
            seen.add(s)
            # Only test services present in /etc/pam.d or 'other'
            if os.path.isdir("/etc/pam.d") and not os.path.isfile(f"/etc/pam.d/{s}") and s != "other":
                continue
            try:
                if p.authenticate(username, password, service=s):
                    logger.info("PAM authentication successful for user %s via service '%s'", username, s)
                    return True
                logger.debug("PAM service '%s' check returned %s: %s", s, p.code, p.reason)
            except Exception as e:
                logger.debug("PAM service '%s' exception: %s", s, e)
    except Exception as exc:
        logger.debug("PAM library auth failed or unavailable: %s", exc)

    # 3. Sudo validation (invalidate cache first, then validate with password)
    try:
        subprocess.run(["sudo", "-k"], capture_output=True, timeout=2)
        proc = subprocess.run(
            ["sudo", "-S", "-p", "", "-v"],
            input=f"{password}\n",
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0:
            logger.info("Sudo validation successful for user %s", username)
            return True
        logger.warning(
            "Sudo auth check failed for user %s (code %d): %s",
            username, proc.returncode, proc.stderr.strip()
        )
    except Exception as exc:
        logger.warning("Sudo auth check exception for %s: %s", username, exc)

    # 4. Doas validation (common on Alpine / postmarketOS)
    if os.path.isfile("/usr/bin/doas") or os.path.isfile("/bin/doas"):
        try:
            proc = subprocess.run(
                ["doas", "-C", "/etc/doas.conf", "true"],
                input=f"{password}\n",
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode == 0:
                logger.info("Doas validation successful for user %s", username)
                return True
        except Exception:
            pass

    logger.warning("All credential verification methods failed for user '%s'", username)
    return False


async def authenticate_user(username: str, password: str) -> dict:
    """
    Authenticate user using native Linux PAM/shadow and return user profile.
    Raises AuthError on invalid credentials.
    """
    user_info = get_local_user_info(username)
    is_valid = await asyncio.to_thread(verify_linux_credentials, username, password)
    if not is_valid:
        raise AuthError("Invalid username or password.")
    return user_info


async def run_command_async(cmd: list[str], timeout_sec: float = 30.0) -> tuple[int, str, str]:
    """Execute a local command asynchronously via the shared executor."""
    from server.core.executor import get_executor
    result = await get_executor().run(cmd, timeout_sec=float(timeout_sec))
    return result.returncode, result.stdout, result.stderr


async def run_user_service_async(uid: int, cmd: list[str], timeout_sec: float = 30.0) -> tuple[int, str, str]:
    """Execute a systemctl --user command with the correct XDG env for the uid."""
    from server.core.executor import get_executor
    env_overrides = {
        "XDG_RUNTIME_DIR": f"/run/user/{uid}",
        "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{uid}/systemd/private",
    }
    result = await get_executor().run(cmd, timeout_sec=float(timeout_sec), env_overrides=env_overrides)
    return result.returncode, result.stdout, result.stderr


async def verify_sudo_password(password: str) -> tuple[bool, str]:
    """
    Validate user password with sudo and refresh Linux sudo timestamp ticket.
    Runs `sudo -S -p '' -v` piping password via stdin.
    """
    proc = None
    try:
        proc = await asyncio.create_subprocess_exec(
            "sudo", "-S", "-p", "", "-v",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        async with asyncio.timeout(10):
            stdout, stderr = await proc.communicate(input=f"{password}\n".encode())
        if proc.returncode == 0:
            return True, ""
        err = stderr.decode().strip() or stdout.decode().strip()
        return False, err or "Invalid password or user is not authorized in sudoers"
    except TimeoutError:
        if proc is not None:
            try:
                proc.kill()
                await proc.wait()
            except ProcessLookupError:
                pass
        return False, "Command timed out"
    except Exception as e:
        return False, str(e)


async def run_sudo_async(
    cmd: list[str],
    password: str | None = None,
    timeout_sec: float = 30.0,
) -> tuple[int, str, str]:
    """Execute a privileged command with sudo via the shared executor."""
    from server.core.executor import get_executor
    if password:
        full_cmd = ["sudo", "-S", "-p", ""] + cmd
        stdin_data = f"{password}\n"
        result = await get_executor().run_with_stdin(full_cmd, stdin_data, timeout_sec=float(timeout_sec))
    else:
        full_cmd = ["sudo", "-n"] + cmd
        result = await get_executor().run(full_cmd, timeout_sec=float(timeout_sec))
    return result.returncode, result.stdout, result.stderr


async def drop_sudo_ticket() -> None:
    """Revoke sudo timestamp ticket (`sudo -k`)."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "sudo", "-k",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await proc.wait()
    except Exception:
        pass
