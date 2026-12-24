from unittest.mock import patch

import pytest

from server.core.executor import CommandResult


@pytest.mark.asyncio
async def test_get_system_services(auth_client, mock_executor):
    mock_executor.register_prefix(
        ["systemctl", "list-units"],
        CommandResult(0, "ssh.service loaded active running OpenSSH server\nnginx.service loaded active running Nginx", ""),
    )
    res = await auth_client.get("/api/system/services")
    assert res.status_code == 200
    data = res.json()
    assert "services" in data
    assert "count" in data


@pytest.mark.asyncio
async def test_get_system_storage(auth_client):
    res = await auth_client.get("/api/system/storage")
    assert res.status_code == 200
    data = res.json()
    assert "disks" in data


@pytest.mark.asyncio
async def test_get_system_processes(auth_client):
    res = await auth_client.get("/api/system/processes?limit=5")
    assert res.status_code == 200
    data = res.json()
    assert "processes" in data
    assert "load" in data
    assert "memory" in data


@pytest.mark.asyncio
async def test_kill_process_admin_gate(auth_client, admin_client, mock_executor):
    # Regular user should be rejected with 403
    res_forbidden = await auth_client.post("/api/system/processes/kill?pid=99999")
    assert res_forbidden.status_code == 403

    # Admin user permitted
    mock_executor.register(["sudo", "kill", "-9", "99999"], CommandResult(0, "", ""))
    with patch("server.api.system.run_sudo_async", return_value=(0, "Killed", "")):
        res_admin = await admin_client.post("/api/system/processes/kill?pid=99999")
        assert res_admin.status_code == 200
        assert res_admin.json()["success"] is True


@pytest.mark.asyncio
async def test_get_system_logs(auth_client):
    res = await auth_client.get("/api/system/logs?limit=5")
    assert res.status_code == 200
    data = res.json()
    assert "logs" in data
    assert "count" in data
    assert isinstance(data["logs"], list)
    if data["logs"]:
        first = data["logs"][0]
        assert "timestamp" in first
        assert "message" in first
        assert "service" in first
        assert "level" in first


@pytest.mark.asyncio
async def test_sse_keepalive_emission_when_idle(auth_client):
    """Verify that `: keepalive\n\n` comment frames are emitted during idle periods.

    Browsers and mobile HTTP clients have internal idle timeouts (~30-60s). The SSE
    keepalive comment frame keeps the TCP pipe alive so the connection isn't terminated
    before new data is available.
    """
    # Connect to the SSE endpoint and wait for at least 20 seconds, verifying keepalive frames
    ws_url = "/api/live?metrics=cpu,ram"
    async with auth_client.stream("GET", ws_url) as stream:
        collected = []
        deadline = asyncio.get_event_loop().time() + 20.0
        async for chunk in stream:
            text = chunk.decode("utf-8", errors="replace").strip()
            if not text:
                continue
            collected.append(text)
            # We expect at least one keepalive comment frame (: keepalive\n\n)
            if text.startswith(": keepalive"):
                pass  # correct
        # Must have seen at least one keepalive comment frame within 20s
        assert any(t.startswith(": keepalive") for t in collected), (
            f"No keepalive comment frame seen in {len(collected)} chunks: {collected}"
        )


@pytest.mark.asyncio
async def test_service_action_rejects_flag_injection(auth_client):
    res = await auth_client.post("/api/services/--version/restart")
    assert res.status_code == 400
    assert "Invalid service name" in res.json()["detail"]


@pytest.mark.asyncio
async def test_service_action_rejects_metacharacters(auth_client):
    res = await auth_client.post("/api/services/nginx;rm/restart")
    assert res.status_code == 400
    assert "Invalid service name" in res.json()["detail"]


@pytest.mark.asyncio
async def test_service_logs_rejects_invalid_service_name(auth_client):
    res = await auth_client.get("/api/services/--all/logs")
    assert res.status_code == 400
    assert "Invalid service name" in res.json()["detail"]


def test_validate_service_name_unit():
    from fastapi import HTTPException

    from server.api.system import validate_service_name

    # Valid service names
    assert validate_service_name("nginx") == "nginx"
    assert validate_service_name("nginx.service") == "nginx.service"
    assert validate_service_name("getty@tty1") == "getty@tty1"
    assert validate_service_name("systemd-resolved") == "systemd-resolved"
    assert validate_service_name("user@1000.service") == "user@1000.service"

    # Invalid service names
    for bad in ["--version", "-H", "nginx;rm", "nginx|sh", "nginx rm", "", "a" * 257]:
        with pytest.raises(HTTPException) as exc_info:
            validate_service_name(bad)
        assert exc_info.value.status_code == 400
        assert "Invalid service name" in exc_info.value.detail


@pytest.mark.asyncio
async def test_kill_process_body_precedence_over_query(admin_client):
    with patch("server.api.system.run_sudo_async", return_value=(0, "Killed", "")) as mock_sudo:
        res = await admin_client.post("/api/processes/kill?pid=invalid", json={"pid": 1234})
        assert res.status_code == 200
        assert res.json()["pid"] == 1234
        mock_sudo.assert_called_once_with(["kill", "-9", "1234"], password=None)


@pytest.mark.asyncio
async def test_kill_process_query_pid_validation_when_body_absent(admin_client):
    with patch("server.api.system.run_sudo_async", return_value=(0, "Killed", "")) as mock_sudo:
        res = await admin_client.post("/api/processes/kill?pid=5678")
        assert res.status_code == 200
        assert res.json()["pid"] == 5678
        mock_sudo.assert_called_once_with(["kill", "-9", "5678"], password=None)

    # Invalid query PID: non-integer string
    res_bad = await admin_client.post("/api/processes/kill?pid=notanint")
    assert res_bad.status_code == 400
    assert "positive integer" in res_bad.json()["detail"]

    # Invalid query PID: zero or negative
    res_zero = await admin_client.post("/api/processes/kill?pid=0")
    assert res_zero.status_code == 400
    assert "positive integer" in res_zero.json()["detail"]


@pytest.mark.asyncio
async def test_system_error_responses(auth_client, admin_client):
    # Invalid service action -> 400; system service without admin -> 403; failed action -> 500
    assert (await auth_client.post("/api/system/services/nginx/invalid")).status_code == 400
    assert (await auth_client.post("/api/system/services/nginx/restart")).status_code == 403
    with patch("server.api.system.run_sudo_async", return_value=(1, "", "unit not found")):
        assert (await admin_client.post("/api/system/services/nginx/restart")).status_code == 500

    # Unmount failure -> 500
    with patch("server.api.system.unmount", return_value={"success": False, "error": "busy"}):
        assert (await admin_client.post("/api/system/storage/unmount?mount_point=/mnt")).status_code == 500

    # Kill process failure -> 500
    with patch("server.api.system.run_sudo_async", return_value=(1, "", "no such process")):
        assert (await admin_client.post("/api/system/processes/kill", json={"pid": 1234})).status_code == 500


def test_system_openapi_error_responses_documented():
    from server.main import app

    paths = app.openapi()["paths"]
    assert "400" in paths["/api/system/services/{service_name}"]["get"]["responses"]
    assert "400" in paths["/api/system/services/{service_name}/logs"]["get"]["responses"]
    assert {"400", "403", "500"} <= set(paths["/api/system/services/{service_name}/{action}"]["post"]["responses"])
    assert {"400", "403", "500"} <= set(paths["/api/system/services/action"]["post"]["responses"])
    assert "500" in paths["/api/system/storage/unmount"]["post"]["responses"]
    assert {"400", "500"} <= set(paths["/api/system/processes/kill"]["post"]["responses"])

