import asyncio
import secrets

import httpx
import pytest

from jobhunter.backend import api


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("TEST_DATABASE", str(tmp_path / "owner.db"))
    monkeypatch.setenv("JWT_SECRET_KEY", secrets.token_hex(32))
    monkeypatch.setenv("ALLOW_REGISTRATION", "false")
    monkeypatch.setattr(api.database_service, "initialize_database", lambda: None)


@pytest.mark.parametrize(
    "key", [None, "", "your-jwt-secret-key-here", "fallback-secret-key-change-in-production"]
)
def test_bad_key_stops_startup(isolated, monkeypatch, key):
    if key is None:
        monkeypatch.delenv("JWT_SECRET_KEY")
    else:
        monkeypatch.setenv("JWT_SECRET_KEY", key)
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        asyncio.run(api.startup_event())


def test_owner_and_registration(isolated, monkeypatch):
    from jobhunter.AuthHandler import get_user_by_username

    async def exercise():
        monkeypatch.setenv("JOBHUNTER_USERNAME", "owner")
        password = secrets.token_hex(16)
        monkeypatch.setenv("JOBHUNTER_PASSWORD", password)
        await api.startup_event()
        monkeypatch.setenv("JOBHUNTER_PASSWORD", secrets.token_hex(16))
        await api.startup_event()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=api.app), base_url="http://test"
        ) as client:
            login = await client.post(
                "/auth/login", json={"username_or_email": "owner", "password": password}
            )
            assert login.status_code == 200
            data = {"username": "guest", "password": password, "email": "guest@example.org"}
            assert (await client.post("/auth/register", json=data)).status_code == 403
            assert get_user_by_username(username="guest") is None
            monkeypatch.setenv("ALLOW_REGISTRATION", "true")
            assert (await client.post("/auth/register", json=data)).status_code == 201
            for origin, allowed in [
                ("https://outside.invalid", False),
                ("http://localhost:8501", True),
            ]:
                res = await client.get("/health", headers={"Origin": origin})
                assert ("access-control-allow-origin" in res.headers) == allowed

    asyncio.run(exercise())
