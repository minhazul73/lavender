"""
User secondary group management service for Lavender.
Handles usermod updates and addgroup/delgroup/gpasswd fallback orchestration.
"""
from collections.abc import Awaitable, Callable

from server.core.executor import get_executor
from server.services.users import get_user_groups
from server.utils.passwd import parse_groups

RunSudoFn = Callable[[list[str]], Awaitable[tuple[int, str, str]]]

EDITABLE_USER_GROUPS = frozenset({
    "wheel", "sudo", "docker", "audio", "video",
    "netdev", "plugdev", "dialout", "input", "camera", "disk", "kvm",
})


async def _default_run_sudo(cmd: list[str]) -> tuple[int, str, str]:
    """Execute a privileged command with non-interactive sudo via the shared executor."""
    result = await get_executor().run(["sudo", "-n", *cmd], timeout=30.0)
    return result.returncode, result.stdout, result.stderr


async def apply_group_member_change(
    username: str,
    group: str,
    *,
    add: bool,
    run_sudo: RunSudoFn | None = None,
) -> str | None:
    """Add or remove a single group membership using Alpine/BusyBox or gpasswd fallback."""
    runner = run_sudo or _default_run_sudo
    primary_cmd = ["addgroup", username, group] if add else ["delgroup", username, group]
    code, _, err = await runner(primary_cmd)
    if code == 0:
        return None

    flag = "-a" if add else "-d"
    code2, _, err2 = await runner(["gpasswd", flag, username, group])
    if code2 == 0:
        return None

    verb = "add to" if add else "remove from"
    return f"{verb} {group}: {err or err2}"


async def fallback_update_groups(
    username: str,
    to_add: set[str],
    to_remove: set[str],
    run_sudo: RunSudoFn | None = None,
) -> list[str]:
    """Apply group additions and removals sequentially when usermod is unavailable."""
    operations = [(g, True) for g in sorted(to_add)] + [(g, False) for g in sorted(to_remove)]
    errors: list[str] = []
    for group, add in operations:
        err = await apply_group_member_change(username, group, add=add, run_sudo=run_sudo)
        if err:
            errors.append(err)
    return errors


async def update_user_groups(
    username: str,
    requested_groups: list[str],
    run_sudo: RunSudoFn | None = None,
) -> tuple[list[str], list[str]]:
    """Update a user's secondary groups via usermod with addgroup/delgroup/gpasswd fallback."""
    runner = run_sudo or _default_run_sudo
    system_groups = {g["name"] for g in parse_groups()}
    valid_requested = {g for g in requested_groups if g in system_groups}

    # Preserve unmanaged secondary groups that the user is already in
    current_user_groups = set(get_user_groups(username))
    unmanaged_groups = (current_user_groups & system_groups) - EDITABLE_USER_GROUPS

    final_groups = sorted(unmanaged_groups | valid_requested)
    groups_arg = ",".join(final_groups)

    code, _, _ = await runner(["usermod", "-G", groups_arg, username])
    if code == 0:
        return final_groups, []

    to_add = valid_requested - current_user_groups
    to_remove = (current_user_groups & EDITABLE_USER_GROUPS) - valid_requested
    err_messages = await fallback_update_groups(
        username, to_add, to_remove, run_sudo=runner
    )
    return final_groups, err_messages
