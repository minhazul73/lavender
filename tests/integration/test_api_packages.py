from unittest.mock import patch

import pytest


@pytest.mark.asyncio
async def test_get_packages_and_legacy_alias(auth_client):
    with patch("server.api.packages.get_installed_packages", return_value=[{"name": "curl", "version": "8.8"}]), \
         patch("server.api.packages.get_upgradable_packages", return_value=[]):
        res1 = await auth_client.get("/api/packages?refresh=false&include_list=true")
        assert res1.status_code == 200
        assert "backend" in res1.json()

        res2 = await auth_client.get("/api/device/packages?refresh=false&include_list=true")
        assert res2.status_code == 200
        assert "backend" in res2.json()


@pytest.mark.asyncio
async def test_packages_search_and_legacy_alias(auth_client):
    with patch("server.api.packages.search_packages", return_value=[{"name": "git", "description": "VCS"}]):
        res1 = await auth_client.get("/api/packages/search?query=git")
        assert res1.status_code == 200
        assert len(res1.json()["results"]) == 1

        res2 = await auth_client.get("/api/device/packages/search?query=git")
        assert res2.status_code == 200
        assert len(res2.json()["results"]) == 1


@pytest.mark.asyncio
async def test_packages_upgrade_admin_gate(auth_client, admin_client):
    res_forbidden = await auth_client.post("/api/packages/upgrade")
    assert res_forbidden.status_code == 403

    with patch("server.api.packages.run_sudo_async", return_value=(0, "Upgraded successfully", "")):
        res_ok = await admin_client.post("/api/packages/upgrade")
        assert res_ok.status_code == 200
        assert res_ok.json()["success"] is True


@pytest.mark.asyncio
async def test_packages_invalid_input_validation(auth_client, admin_client):
    # Malicious package names starting with flags
    res = await admin_client.post("/api/packages/install?package=--malicious")
    assert res.status_code == 400

    # Malicious query string
    res_q = await auth_client.get("/api/packages/search?query=--flag")
    assert res_q.status_code == 400


@pytest.mark.asyncio
async def test_packages_error_responses(admin_client, auth_client):
    from unittest.mock import MagicMock

    mock_mgr = MagicMock()
    mock_mgr.get_upgrade_command.return_value = []
    mock_mgr.get_install_command.return_value = []
    mock_mgr.get_remove_command.return_value = []

    with patch("server.api.packages.get_package_manager", return_value=mock_mgr):
        assert (await admin_client.post("/api/packages/upgrade")).status_code == 400
        assert (await admin_client.post("/api/packages/install?package=curl")).status_code == 400
        assert (await admin_client.post("/api/packages/remove?package=curl")).status_code == 400

    mock_mgr.get_upgrade_command.return_value = ["apt-get", "upgrade"]
    mock_mgr.get_install_command.return_value = ["apt-get", "install", "curl"]
    mock_mgr.get_remove_command.return_value = ["apt-get", "remove", "curl"]
    with patch("server.api.packages.get_package_manager", return_value=mock_mgr), \
         patch("server.api.packages.run_sudo_async", return_value=(1, "", "failed")):
        assert (await admin_client.post("/api/packages/upgrade")).status_code == 500
        assert (await admin_client.post("/api/packages/install?package=curl")).status_code == 500
        assert (await admin_client.post("/api/packages/remove?package=curl")).status_code == 500

    assert (await auth_client.get("/api/packages/info?package=--bad")).status_code == 400


def test_packages_openapi_error_responses_documented():
    from server.main import app

    paths = app.openapi()["paths"]
    assert {"400", "500"} <= set(paths["/api/packages/upgrade"]["post"]["responses"])
    assert {"400", "500"} <= set(paths["/api/packages/install"]["post"]["responses"])
    assert {"400", "500"} <= set(paths["/api/packages/remove"]["post"]["responses"])
    assert "400" in paths["/api/packages/search"]["get"]["responses"]
    assert "400" in paths["/api/packages/info"]["get"]["responses"]
