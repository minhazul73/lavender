import time

import pytest

from server.auth.session import SessionStore, UserSession


@pytest.mark.asyncio
async def test_session_lifecycle():
    store = SessionStore()
    user_info = {
        "uid": 1000,
        "gid": 1000,
        "home": "/home/alice",
        "shell": "/bin/bash",
        "groups": ["alice", "wheel"],
    }
    session = await store.create("alice", user_info)
    assert session.username == "alice"
    assert session.uid == 1000
    assert session.can_elevate()
    assert not session.is_elevated()

    # Sign token
    token = store.sign_session_id(session.session_id)
    assert token is not None
    verified_sid = store.verify_token(token)
    assert verified_sid == session.session_id

    # Retrieve session
    fetched = await store.get(session.session_id)
    assert fetched is not None
    assert fetched.username == "alice"

    # Elevation
    session.elevate(timeout_minutes=15)
    assert session.is_elevated()
    assert session.admin_remaining_seconds() > 0

    session.drop_elevation()
    assert not session.is_elevated()

    # Deletion
    await store.delete(session.session_id)
    assert await store.get(session.session_id) is None


@pytest.mark.asyncio
async def test_session_idle_cleanup():
    store = SessionStore()
    user_info = {"uid": 1001, "gid": 1001, "home": "/home/bob", "shell": "/bin/sh", "groups": []}
    session = await store.create("bob", user_info)

    # Artificially age the session past 60 minutes
    session.last_used = time.time() - 3700

    # Getting aged session should trigger expiration
    fetched = await store.get(session.session_id)
    assert fetched is None


@pytest.mark.asyncio
async def test_session_cleanup_idle_removes_expired_and_releases_lock():
    """Verify cleanup_idle removes expired sessions and releases lock before logging."""
    store = SessionStore()
    user_info = {"uid": 1002, "gid": 1002, "home": "/home/charlie", "shell": "/bin/sh", "groups": []}
    session = await store.create("charlie", user_info)
    session.last_used = time.time() - 4000

    await store.cleanup_idle()
    assert session.session_id not in store._sessions
    assert not store._lock.locked()


@pytest.mark.asyncio
async def test_session_store_max_sessions_eviction(monkeypatch):
    import server.auth.session as session_mod
    monkeypatch.setattr(session_mod, "MAX_SESSIONS", 3)

    store = SessionStore()
    u1 = await store.create("user1", {"uid": 1001, "gid": 1001})
    u1.last_used = time.time() - 100
    u2 = await store.create("user2", {"uid": 1002, "gid": 1002})
    u2.last_used = time.time() - 50
    u3 = await store.create("user3", {"uid": 1003, "gid": 1003})
    u3.last_used = time.time() - 10

    assert len(store._sessions) == 3

    # Adding 4th session when at max capacity should evict oldest (u1)
    u4 = await store.create("user4", {"uid": 1004, "gid": 1004})
    assert len(store._sessions) == 3
    assert u1.session_id not in store._sessions
    assert u2.session_id in store._sessions
    assert u3.session_id in store._sessions
    assert u4.session_id in store._sessions

    # If idle/expired sessions exist, all expired sessions should be evicted
    u2.last_used = time.time() - 4000  # expired
    u3.last_used = time.time() - 4000  # expired
    u5 = await store.create("user5", {"uid": 1005, "gid": 1005})
    assert len(store._sessions) == 2
    assert u2.session_id not in store._sessions
    assert u3.session_id not in store._sessions
    assert u4.session_id in store._sessions
    assert u5.session_id in store._sessions



@pytest.mark.asyncio
async def test_session_store_preserves_dev_session_active(monkeypatch):
    import server.auth.session as session_mod
    monkeypatch.setattr(session_mod, "MAX_SESSIONS", 3)

    store = SessionStore()
    dev_session = UserSession(
        session_id="dev-session-active",
        username="developer",
        uid=1000,
        gid=1000,
        home="/home/developer",
        shell="/bin/bash",
    )
    dev_session.last_used = time.time() - 500  # oldest
    store._sessions["dev-session-active"] = dev_session

    u1 = await store.create("user1", {"uid": 1001, "gid": 1001})
    u1.last_used = time.time() - 200
    u2 = await store.create("user2", {"uid": 1002, "gid": 1002})
    u2.last_used = time.time() - 100

    assert len(store._sessions) == 3

    # Creating a 4th session at max capacity:
    # dev-session-active is the oldest, but should be preserved; u1 (oldest eligible) should be evicted.
    u3 = await store.create("user3", {"uid": 1003, "gid": 1003})
    assert len(store._sessions) == 3
    assert "dev-session-active" in store._sessions
    assert u1.session_id not in store._sessions
    assert u2.session_id in store._sessions
    assert u3.session_id in store._sessions


@pytest.mark.asyncio
async def test_periodic_session_cleanup_logs_exceptions():
    import asyncio
    from unittest.mock import AsyncMock, patch

    from server.main import _periodic_session_cleanup

    with patch("server.main.session_store.cleanup_idle", new_callable=AsyncMock) as mock_cleanup, \
         patch("server.main.asyncio.sleep", new_callable=AsyncMock) as mock_sleep, \
         patch("server.main.logger.exception") as mock_log_exception:

        mock_cleanup.side_effect = [RuntimeError("database failure"), asyncio.CancelledError()]
        mock_sleep.side_effect = [None, None]

        try:
            await _periodic_session_cleanup()
        except asyncio.CancelledError:
            pass

        mock_log_exception.assert_called_once()
        assert "periodic session cleanup" in mock_log_exception.call_args[0][0]


@pytest.mark.asyncio
async def test_verify_token_rejects_invalid_and_non_dict_tokens():
    store = SessionStore()
    assert store.verify_token("tampered.token") is None
    assert store.verify_token("") is None
    assert store.verify_token(None) is None  # type: ignore[arg-type]

    non_dict_token = store._serializer.dumps(["not", "a", "dict"])
    assert store.verify_token(non_dict_token) is None


@pytest.mark.asyncio
async def test_session_cleanup_idle_keeps_active_sessions():
    store = SessionStore()
    active = await store.create("active_user", {"uid": 1003, "gid": 1003})
    expired = await store.create("expired_user", {"uid": 1004, "gid": 1004})
    expired.last_used = time.time() - 4000

    await store.cleanup_idle()
    assert active.session_id in store._sessions
    assert expired.session_id not in store._sessions

