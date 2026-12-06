"""
User Management and Access Control API routes for Lavender.
Provides user inspection, active sessions, SSH key management, groups editing, and password updates.
"""
import asyncio
import os

from fastapi import APIRouter, Depends, HTTPException

from server.auth.bridge import run_sudo_async
from server.auth.deps import require_admin, require_session
from server.auth.session import UserSession
from server.core.executor import get_executor
from server.services.users import (
    add_user_ssh_key,
    build_user_to_groups_map,
    delete_user_ssh_key,
    get_active_sessions,
    get_categorized_groups,
    get_current_user,
    get_human_users,
    get_login_history,
    get_security_posture,
    get_sudoers_info,
    get_system_users,
    get_user_groups,
    get_user_ssh_keys,
)
from server.utils.passwd import parse_all_passwd_users, parse_groups

router = APIRouter()

_MISSING_TTY_MSG = "Missing TTY name"
_MODIFY_KEYS_ADMIN_MSG = "Admin privileges required to modify other users' keys"
_PASSWORD_LENGTH_MSG = "Password must be at least 4 characters"
_EDITABLE_USER_GROUPS = frozenset({
    "wheel", "sudo", "docker", "audio", "video",
    "netdev", "plugdev", "dialout", "input", "camera", "disk", "kvm",
})


async def _apply_group_member_change(username: str, group: str, *, add: bool) -> str | None:
    """Add or remove a single group membership using Alpine/BusyBox or gpasswd fallback."""
    primary_cmd = ["addgroup", username, group] if add else ["delgroup", username, group]
    code, _, err = await run_sudo_async(primary_cmd)
    if code == 0:
        return None

    flag = "-a" if add else "-d"
    code2, _, err2 = await run_sudo_async(["gpasswd", flag, username, group])
    if code2 == 0:
        return None

    verb = "add to" if add else "remove from"
    return f"{verb} {group}: {err or err2}"


async def _fallback_update_groups(
    username: str, to_add: set[str], to_remove: set[str]
) -> list[str]:
    """Apply group additions and removals sequentially when usermod is unavailable."""
    operations = [(g, True) for g in sorted(to_add)] + [(g, False) for g in sorted(to_remove)]
    errors: list[str] = []
    for group, add in operations:
        err = await _apply_group_member_change(username, group, add=add)
        if err:
            errors.append(err)
    return errors


@router.get("", summary="Get users, groups, and access control overview")
@router.get("/", include_in_schema=False)
@router.get("/users", include_in_schema=False)
async def api_users(session: UserSession = Depends(require_session)):
    """Get user, session, group, and access control information."""
    username = session.username if session else None
    user_to_groups = await asyncio.to_thread(build_user_to_groups_map)
    (
        human_users,
        system_users,
        categorized_groups,
        active_sessions,
        login_history,
        security_posture,
        current_user_info,
        sudoers_info,
    ) = await asyncio.gather(
        asyncio.to_thread(get_human_users, username, user_to_groups),
        asyncio.to_thread(get_system_users, user_to_groups),
        asyncio.to_thread(get_categorized_groups),
        asyncio.to_thread(get_active_sessions),
        asyncio.to_thread(get_login_history, 10),
        asyncio.to_thread(get_security_posture),
        asyncio.to_thread(get_current_user),
        asyncio.to_thread(get_sudoers_info),
    )

    active_sessions_count = len(active_sessions)
    human_users_count = len(human_users)
    total_ssh_keys = sum(u.get("ssh_keys_count", 0) for u in human_users)
    is_elevated = session.is_elevated() if session else False

    return {
        "human_users": human_users,
        "system_users": system_users,
        "groups_categorized": categorized_groups,
        "active_sessions": active_sessions,
        "login_history": login_history,
        "security": security_posture,
        "metrics": {
            "active_sessions_count": active_sessions_count,
            "human_users_count": human_users_count,
            "total_ssh_keys": total_ssh_keys,
            "is_elevated": is_elevated,
        },
        # Backwards compatibility
        "users": human_users,
        "all_users": system_users,
        "groups": categorized_groups,
        "current_user": current_user_info,
        "sudoers": sudoers_info,
    }


@router.post(
    "/session/terminate",
    summary="Terminate active user session",
    responses={400: {"description": _MISSING_TTY_MSG}},
)
@router.post(
    "/users/session/terminate",
    include_in_schema=False,
    responses={400: {"description": _MISSING_TTY_MSG}},
)
async def api_terminate_session(
    payload: dict,
    session: UserSession = Depends(require_admin),
):
    """Terminate an active terminal or SSH session (Admin gated)."""
    tty = payload.get("tty", "").strip()
    if not tty:
        raise HTTPException(status_code=400, detail=_MISSING_TTY_MSG)
    clean_tty = os.path.basename(tty)
    code, out, err = await run_sudo_async(["pkill", "-9", "-t", clean_tty])
    if code != 0 and "No such process" in (out + err):
        await run_sudo_async(["loginctl", "terminate-session", clean_tty])
    return {"success": True, "message": f"Session on {clean_tty} terminated"}


@router.get(
    "/{username}/ssh-keys",
    summary="Get user public SSH keys",
    responses={403: {"description": "Administrative privileges required to view other users' keys"}},
)
@router.get(
    "/users/{username}/ssh-keys",
    include_in_schema=False,
    responses={403: {"description": "Administrative privileges required to view other users' keys"}},
)
async def api_get_ssh_keys(
    username: str,
    session: UserSession = Depends(require_session),
):
    """Get installed public SSH keys for a user."""
    if session.username != username and not session.is_elevated():
        raise HTTPException(status_code=403, detail="Admin privileges required to view other users' keys")
    keys = await asyncio.to_thread(get_user_ssh_keys, username)
    return {"username": username, "keys": keys}


@router.post(
    "/{username}/ssh-keys",
    summary="Add public SSH key to user",
    responses={
        400: {"description": "Key content is missing or invalid"},
        403: {"description": _MODIFY_KEYS_ADMIN_MSG},
    },
)
@router.post(
    "/users/{username}/ssh-keys",
    include_in_schema=False,
    responses={
        400: {"description": "Key content is missing or invalid"},
        403: {"description": _MODIFY_KEYS_ADMIN_MSG},
    },
)
async def api_add_ssh_key(
    username: str,
    payload: dict,
    session: UserSession = Depends(require_session),
):
    """Add a public SSH key to a user's authorized_keys."""
    if session.username != username and not session.is_elevated():
        raise HTTPException(status_code=403, detail=_MODIFY_KEYS_ADMIN_MSG)
    key = payload.get("key", "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="Key content is required")
    success = await asyncio.to_thread(add_user_ssh_key, username, key)
    if not success:
        raise HTTPException(status_code=400, detail="Invalid public key format or failed to write")
    return {"success": True, "message": "SSH key added successfully"}


@router.delete(
    "/{username}/ssh-keys/{key_index}",
    summary="Delete public SSH key",
    responses={
        400: {"description": "Failed to delete SSH key"},
        403: {"description": _MODIFY_KEYS_ADMIN_MSG},
    },
)
@router.delete(
    "/users/{username}/ssh-keys/{key_index}",
    include_in_schema=False,
    responses={
        400: {"description": "Failed to delete SSH key"},
        403: {"description": _MODIFY_KEYS_ADMIN_MSG},
    },
)
async def api_delete_ssh_key(
    username: str,
    key_index: int,
    session: UserSession = Depends(require_session),
):
    """Delete a public SSH key by index."""
    if session.username != username and not session.is_elevated():
        raise HTTPException(status_code=403, detail=_MODIFY_KEYS_ADMIN_MSG)
    success = await asyncio.to_thread(delete_user_ssh_key, username, key_index)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to delete key")
    return {"success": True, "message": "SSH key removed"}


@router.post(
    "/{username}/groups",
    summary="Update secondary groups for user",
    responses={
        400: {"description": "Invalid groups payload"},
        404: {"description": "User does not exist"},
        500: {"description": "Failed to update user groups"},
    },
)
@router.post(
    "/users/{username}/groups",
    include_in_schema=False,
    responses={
        400: {"description": "Invalid groups payload"},
        404: {"description": "User does not exist"},
        500: {"description": "Failed to update user groups"},
    },
)
async def api_update_user_groups(
    username: str,
    payload: dict,
    session: UserSession = Depends(require_admin),
):
    """Update secondary groups for a user safely (Admin gated)."""
    groups = payload.get("groups", [])
    if not isinstance(groups, list):
        raise HTTPException(status_code=400, detail="Groups must be a list of group names")

    # Verify user exists
    all_users = await asyncio.to_thread(parse_all_passwd_users)
    if not any(u["name"] == username for u in all_users):
        raise HTTPException(status_code=404, detail=f"User '{username}' does not exist")

    # Query system groups so we never pass a non-existent group
    system_groups = {g["name"] for g in parse_groups()}
    valid_requested = {g for g in groups if g in system_groups}

    # Preserve unmanaged secondary groups that the user is already in
    current_user_groups = set(get_user_groups(username))
    unmanaged_groups = (current_user_groups & system_groups) - _EDITABLE_USER_GROUPS

    final_groups = sorted(unmanaged_groups | valid_requested)
    groups_arg = ",".join(final_groups)

    # 1. Try standard usermod -G
    code, _, _ = await run_sudo_async(["usermod", "-G", groups_arg, username])
    if code != 0:
        # Fallback for Alpine / BusyBox: addgroup and delgroup
        to_add = valid_requested - current_user_groups
        to_remove = (current_user_groups & _EDITABLE_USER_GROUPS) - valid_requested
        err_messages = await _fallback_update_groups(username, to_add, to_remove)
        if err_messages:
            raise HTTPException(status_code=500, detail=f"Failed to update groups: {'; '.join(err_messages)}")

    return {"success": True, "message": f"Updated groups for {username}", "groups": final_groups}


@router.post(
    "/{username}/password",
    summary="Change user password",
    responses={
        400: {"description": _PASSWORD_LENGTH_MSG},
        403: {"description": "Administrative privileges required"},
        500: {"description": "Failed to change password"},
    },
)
@router.post(
    "/users/{username}/password",
    include_in_schema=False,
    responses={
        400: {"description": _PASSWORD_LENGTH_MSG},
        403: {"description": "Administrative privileges required"},
        500: {"description": "Failed to change password"},
    },
)
async def api_change_password(
    username: str,
    payload: dict,
    session: UserSession = Depends(require_session),
):
    """Change user password (Self or Admin gated)."""
    if session.username != username and not session.is_elevated():
        raise HTTPException(status_code=403, detail="Admin privileges required")
    new_pass = payload.get("new_password", "").strip()
    if not new_pass or len(new_pass) < 4:
        raise HTTPException(status_code=400, detail=_PASSWORD_LENGTH_MSG)

    # Update password via chpasswd using executor run_with_stdin
    executor = get_executor()
    res = await executor.run_with_stdin(
        ["sudo", "-n", "chpasswd"],
        stdin_data=f"{username}:{new_pass}\n",
        timeout=10,
    )
    if res.returncode != 0:
        err = res.stderr or res.stdout
        raise HTTPException(status_code=500, detail=f"Failed to change password: {err}")
    return {"success": True, "message": f"Password successfully updated for {username}"}
