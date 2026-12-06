from unittest.mock import AsyncMock, call

import pytest

from server.core.executor import CommandResult
from server.services.user_groups import (
    apply_group_member_change,
    fallback_update_groups,
    update_user_groups,
)


@pytest.mark.asyncio
async def test_apply_group_member_change_add_and_remove_fallback():
    add_runner = AsyncMock(side_effect=[(0, "", "")])
    assert await apply_group_member_change("alice", "docker", add=True, run_sudo=add_runner) is None
    assert add_runner.await_args_list == [call(["addgroup", "alice", "docker"])]

    add_fallback = AsyncMock(side_effect=[(1, "", "no addgroup"), (0, "", "")])
    assert await apply_group_member_change("alice", "docker", add=True, run_sudo=add_fallback) is None
    assert add_fallback.await_args_list == [
        call(["addgroup", "alice", "docker"]),
        call(["gpasswd", "-a", "alice", "docker"]),
    ]

    add_fail = AsyncMock(side_effect=[(1, "", "addgroup err"), (1, "", "gpasswd err")])
    err = await apply_group_member_change("alice", "docker", add=True, run_sudo=add_fail)
    assert err == "add to docker: addgroup err"
    assert add_fail.await_args_list == [
        call(["addgroup", "alice", "docker"]),
        call(["gpasswd", "-a", "alice", "docker"]),
    ]

    rm_fallback = AsyncMock(side_effect=[(1, "", "no delgroup"), (0, "", "")])
    assert await apply_group_member_change("alice", "wheel", add=False, run_sudo=rm_fallback) is None
    assert rm_fallback.await_args_list == [
        call(["delgroup", "alice", "wheel"]),
        call(["gpasswd", "-d", "alice", "wheel"]),
    ]

    rm_fail = AsyncMock(side_effect=[(1, "", ""), (1, "", "gpasswd -d failed")])
    err_rm = await apply_group_member_change("alice", "wheel", add=False, run_sudo=rm_fail)
    assert err_rm == "remove from wheel: gpasswd -d failed"
    assert rm_fail.await_args_list == [
        call(["delgroup", "alice", "wheel"]),
        call(["gpasswd", "-d", "alice", "wheel"]),
    ]


@pytest.mark.asyncio
async def test_fallback_update_groups_orders_additions_then_removals():
    runner = AsyncMock(
        side_effect=[
            (0, "", ""),
            (1, "", "add fail"),
            (1, "", "gpasswd add fail"),
            (0, "", ""),
        ]
    )
    errors = await fallback_update_groups(
        "alice",
        to_add={"video", "audio"},
        to_remove={"wheel"},
        run_sudo=runner,
    )
    assert errors == ["add to video: add fail"]
    assert runner.await_args_list == [
        call(["addgroup", "alice", "audio"]),
        call(["addgroup", "alice", "video"]),
        call(["gpasswd", "-a", "alice", "video"]),
        call(["delgroup", "alice", "wheel"]),
    ]


@pytest.mark.asyncio
async def test_update_user_groups_preserves_unmanaged_and_uses_default_executor(
    mock_executor, monkeypatch
):
    monkeypatch.setattr(
        "server.services.user_groups.parse_groups",
        lambda: [
            {"name": "wheel", "members": []},
            {"name": "docker", "members": []},
            {"name": "custom", "members": []},
        ],
    )
    monkeypatch.setattr(
        "server.services.user_groups.get_user_groups",
        lambda _u: ["wheel", "custom"],
    )
    mock_executor.register(["sudo", "-n", "usermod", "-G", "custom,docker", "alice"], CommandResult(0, "", ""))

    final_groups, errors = await update_user_groups("alice", ["docker", "nonexistent"])
    assert final_groups == ["custom", "docker"]
    assert errors == []
    assert [c["cmd"] for c in mock_executor.calls] == [
        ["sudo", "-n", "usermod", "-G", "custom,docker", "alice"]
    ]


@pytest.mark.asyncio
async def test_update_user_groups_fallback_returns_errors(monkeypatch):
    monkeypatch.setattr(
        "server.services.user_groups.parse_groups",
        lambda: [
            {"name": "wheel", "members": []},
            {"name": "docker", "members": []},
        ],
    )
    monkeypatch.setattr("server.services.user_groups.get_user_groups", lambda _u: ["wheel"])

    runner = AsyncMock(
        side_effect=[
            (1, "", "usermod unavailable"),
            (0, "", ""),
            (1, "", "delgroup err"),
            (1, "", "gpasswd err"),
        ]
    )
    final_groups, errors = await update_user_groups("alice", ["docker"], run_sudo=runner)
    assert final_groups == ["docker"]
    assert errors == ["remove from wheel: delgroup err"]
    assert runner.await_args_list == [
        call(["usermod", "-G", "docker", "alice"]),
        call(["addgroup", "alice", "docker"]),
        call(["delgroup", "alice", "wheel"]),
        call(["gpasswd", "-d", "alice", "wheel"]),
    ]
