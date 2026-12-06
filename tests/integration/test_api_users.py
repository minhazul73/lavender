from unittest.mock import patch

import pytest

from server.core.executor import CommandResult


@pytest.mark.asyncio
async def test_get_users_and_legacy_alias(auth_client):
    res1 = await auth_client.get("/api/users")
    assert res1.status_code == 200
    data1 = res1.json()
    assert "human_users" in data1
    assert "metrics" in data1

    res2 = await auth_client.get("/api/device/users")
    assert res2.status_code == 200
    data2 = res2.json()
    assert "human_users" in data2
    assert "metrics" in data2


@pytest.mark.asyncio
async def test_ssh_keys_crud(auth_client, regular_session):
    with patch("server.api.users.get_user_ssh_keys", return_value=["ssh-ed25519 AAAAC3Nza mock@key"]):
        res1 = await auth_client.get(f"/api/users/{regular_session.username}/ssh-keys")
        assert res1.status_code == 200
        assert len(res1.json()["keys"]) == 1

        res2 = await auth_client.get(f"/api/device/users/{regular_session.username}/ssh-keys")
        assert res2.status_code == 200
        assert len(res2.json()["keys"]) == 1


@pytest.mark.asyncio
async def test_session_terminate_admin_gate(auth_client, admin_client):
    res_forbidden = await auth_client.post("/api/users/session/terminate", json={"tty": "pts/2"})
    assert res_forbidden.status_code == 403

    with patch("server.api.users.run_sudo_async", return_value=(0, "", "")):
        res_ok = await admin_client.post("/api/users/session/terminate", json={"tty": "pts/2"})
        assert res_ok.status_code == 200
        assert res_ok.json()["success"] is True


@pytest.mark.asyncio
async def test_change_password(auth_client, regular_session, mock_executor):
    mock_executor.set_default(CommandResult(0, "", ""))
    res = await auth_client.post(
        f"/api/users/{regular_session.username}/password",
        json={"new_password": "brand_new_secret_pwd"},
    )
    assert res.status_code == 200
    assert res.json()["success"] is True


@pytest.mark.asyncio
async def test_update_user_groups(admin_client, monkeypatch):
    from unittest.mock import AsyncMock, call

    monkeypatch.setattr(
        "server.api.users.parse_all_passwd_users",
        lambda: [{"name": "alice", "is_human": True}],
    )
    monkeypatch.setattr(
        "server.services.user_groups.parse_groups",
        lambda: [{"name": "wheel", "gid": 10, "members": []}],
    )
    monkeypatch.setattr(
        "server.services.user_groups.get_user_groups",
        lambda username: ["wheel"],
    )
    mock_sudo = AsyncMock(return_value=(0, "", ""))
    monkeypatch.setattr("server.api.users.run_sudo_async", mock_sudo)

    res = await admin_client.post(
        "/api/users/alice/groups",
        json={"groups": ["wheel"]},
    )
    assert res.status_code == 200
    assert res.json()["success"] is True
    assert mock_sudo.await_args_list == [call(["usermod", "-G", "wheel", "alice"])]


@pytest.mark.asyncio
async def test_users_error_paths(auth_client, admin_client, regular_session, mock_executor, monkeypatch):
    from unittest.mock import AsyncMock

    # Terminate session missing TTY -> 400
    res = await admin_client.post("/api/users/session/terminate", json={"tty": "  "})
    assert res.status_code == 400

    # View/add/delete SSH keys for another user as non-admin -> 403
    assert (await auth_client.get("/api/users/otheruser/ssh-keys")).status_code == 403
    assert (await auth_client.post("/api/users/otheruser/ssh-keys", json={"key": "ssh-ed25519 AAAA"})).status_code == 403
    assert (await auth_client.delete("/api/users/otheruser/ssh-keys/0")).status_code == 403

    # Add empty or invalid SSH key -> 400
    assert (await auth_client.post(f"/api/users/{regular_session.username}/ssh-keys", json={"key": ""})).status_code == 400
    with patch("server.api.users.add_user_ssh_key", return_value=False):
        assert (
            await auth_client.post(
                f"/api/users/{regular_session.username}/ssh-keys",
                json={"key": "invalid-key"},
            )
        ).status_code == 400

    # Delete SSH key failure -> 400
    with patch("server.api.users.delete_user_ssh_key", return_value=False):
        assert (
            await auth_client.delete(f"/api/users/{regular_session.username}/ssh-keys/99")
        ).status_code == 400

    # Update groups invalid type -> 400, missing user -> 404, command failure -> 500
    assert (await admin_client.post("/api/users/alice/groups", json={"groups": "wheel"})).status_code == 400
    monkeypatch.setattr("server.api.users.parse_all_passwd_users", lambda: [])
    assert (await admin_client.post("/api/users/missing/groups", json={"groups": ["wheel"]})).status_code == 404

    monkeypatch.setattr("server.api.users.parse_all_passwd_users", lambda: [{"name": "alice"}])
    monkeypatch.setattr("server.services.user_groups.parse_groups", lambda: [{"name": "wheel", "members": []}])
    monkeypatch.setattr("server.services.user_groups.get_user_groups", lambda _u: [])
    monkeypatch.setattr("server.api.users.run_sudo_async", AsyncMock(return_value=(1, "", "sudo error")))
    assert (await admin_client.post("/api/users/alice/groups", json={"groups": ["wheel"]})).status_code == 500

    # Change password: 403 for other user, 400 for short password, 500 on failure
    assert (await auth_client.post("/api/users/otheruser/password", json={"new_password": "secret"})).status_code == 403
    assert (
        await auth_client.post(f"/api/users/{regular_session.username}/password", json={"new_password": "ab"})
    ).status_code == 400
    mock_executor.set_default(CommandResult(1, "", "chpasswd failed"))
    assert (
        await auth_client.post(f"/api/users/{regular_session.username}/password", json={"new_password": "validpass"})
    ).status_code == 500


def test_users_openapi_error_responses_documented():
    from server.main import app

    schema = app.openapi()
    paths = schema["paths"]
    assert "400" in paths["/api/users/session/terminate"]["post"]["responses"]
    assert "403" in paths["/api/users/{username}/ssh-keys"]["get"]["responses"]
    assert {"400", "403"} <= set(paths["/api/users/{username}/ssh-keys"]["post"]["responses"])
    assert {"400", "403"} <= set(paths["/api/users/{username}/ssh-keys/{key_index}"]["delete"]["responses"])
    assert {"400", "404", "500"} <= set(paths["/api/users/{username}/groups"]["post"]["responses"])
    assert {"400", "403", "500"} <= set(paths["/api/users/{username}/password"]["post"]["responses"])


@pytest.mark.asyncio
async def test_update_user_groups_fallback_gpasswd_and_removal_errors(admin_client, monkeypatch):
    from unittest.mock import AsyncMock, call

    monkeypatch.setattr("server.api.users.parse_all_passwd_users", lambda: [{"name": "alice"}])
    monkeypatch.setattr(
        "server.services.user_groups.parse_groups",
        lambda: [
            {"name": "wheel", "members": []},
            {"name": "docker", "members": []},
            {"name": "custom", "members": []},
        ],
    )
    monkeypatch.setattr("server.services.user_groups.get_user_groups", lambda _u: ["wheel", "custom"])

    # usermod fails; addgroup fails -> gpasswd -a succeeds; delgroup succeeds
    mock_sudo = AsyncMock(
        side_effect=[
            (1, "", "usermod missing"),  # usermod
            (1, "", "addgroup failed"),  # addgroup docker
            (0, "", ""),                 # gpasswd -a docker
            (0, "", ""),                 # delgroup wheel
        ]
    )
    monkeypatch.setattr("server.api.users.run_sudo_async", mock_sudo)
    res_ok = await admin_client.post("/api/users/alice/groups", json={"groups": ["docker"]})
    assert res_ok.status_code == 200
    assert res_ok.json()["groups"] == ["custom", "docker"]
    assert mock_sudo.await_args_list == [
        call(["usermod", "-G", "custom,docker", "alice"]),
        call(["addgroup", "alice", "docker"]),
        call(["gpasswd", "-a", "alice", "docker"]),
        call(["delgroup", "alice", "wheel"]),
    ]

    # Removal fails on both delgroup and gpasswd -d -> 500 with error detail
    mock_sudo_fail = AsyncMock(
        side_effect=[
            (1, "", "usermod missing"),
            (1, "", "delgroup err"),
            (1, "", "gpasswd err"),
        ]
    )
    monkeypatch.setattr("server.api.users.run_sudo_async", mock_sudo_fail)
    res_fail = await admin_client.post("/api/users/alice/groups", json={"groups": []})
    assert res_fail.status_code == 500
    assert "remove from wheel" in res_fail.json()["detail"]
    assert mock_sudo_fail.await_args_list == [
        call(["usermod", "-G", "custom", "alice"]),
        call(["delgroup", "alice", "wheel"]),
        call(["gpasswd", "-d", "alice", "wheel"]),
    ]
