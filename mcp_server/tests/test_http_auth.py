import asyncio
import secrets
import time
import traceback
from contextlib import asynccontextmanager

import httpx
import jwt
import pytest
from anyio import create_memory_object_stream, create_task_group
from cryptography.hazmat.primitives.asymmetric import rsa
from jobhunter_mcp.server import http_app
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


@asynccontextmanager
async def lifespan(app):
    sender, receiver = create_memory_object_stream(1)
    events, responses = create_memory_object_stream(1)
    async with create_task_group() as group:
        group.start_soon(app, {"type": "lifespan"}, receiver.receive, events.send)
        await sender.send({"type": "lifespan.startup"})
        assert (await responses.receive())["type"] == "lifespan.startup.complete"
        yield
        await sender.send({"type": "lifespan.shutdown"})
        assert (await responses.receive())["type"] == "lifespan.shutdown.complete"


def test_public_host_requires_token(monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_HOSTS", "tools.example.org")
    monkeypatch.delenv("MCP_AUTH_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="MCP_AUTH_TOKEN"):
        http_app()


def test_authenticated_tools(monkeypatch):
    token = secrets.token_hex(32)
    monkeypatch.setenv("MCP_ALLOWED_HOSTS", "tools.example.org")
    monkeypatch.setenv("MCP_ALLOWED_ORIGINS", "https://ui.example.org")
    monkeypatch.setenv("MCP_AUTH_TOKEN", token)
    app = http_app()

    async def exercise():
        url = "https://tools.example.org/mcp"
        async with lifespan(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app)
        ) as client:
            assert (await client.get(url)).status_code == 401
            assert (
                await client.post(url, headers={"Authorization": "Bearer wrong"})
            ).status_code == 401
            client.headers["Authorization"] = "Bearer " + token
            client.headers["Origin"] = "https://ui.example.org"
            assert (
                await client.post(url, headers={"Host": "other.invalid"}, json={})
            ).status_code == 421
            assert (
                await client.post(url, headers={"Origin": "https://other.invalid"}, json={})
            ).status_code == 403
            async with streamable_http_client(url, http_client=client) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    assert (await session.list_tools()).tools

    asyncio.run(asyncio.wait_for(exercise(), timeout=10))


URL = "https://tools.example.org/mcp"
METADATA = "https://tools.example.org/.well-known/oauth-protected-resource/mcp"
ISSUER = "https://issuer.example.org/pool"


@pytest.fixture(scope="module")
def signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def oauth(monkeypatch, signing_key):
    monkeypatch.delenv("MCP_AUTH_TOKEN", raising=False)
    monkeypatch.setenv("MCP_ALLOWED_HOSTS", "tools.example.org")
    for field, value in {
        "ISSUER": ISSUER,
        "RESOURCE_URL": URL,
        "JWKS_URL": ISSUER + "/keys",
        "OWNER_SUB": "owner",
        "CLIENT_IDS": "desktop, cli, web, editor",
        "SCOPE": "jobs/use",
    }.items():
        monkeypatch.setenv("MCP_OAUTH_" + field, value)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(signing_key.public_key(), as_dict=True)
    monkeypatch.setattr(
        jwt.PyJWKClient, "fetch_data", lambda self: {"keys": [dict(jwk, kid="test", alg="RS256")]}
    )

    def issue(key=signing_key, typ="JWT", **changes):
        claims = dict(
            iss=ISSUER,
            aud=URL,
            client_id="cli",
            sub="owner",
            token_use="access",
            exp=int(time.time()) + 120,
            scope="openid jobs/use",
        )
        claims.update(changes)
        return jwt.encode(
            {k: v for k, v in claims.items() if v is not None},
            key,
            algorithm="RS256",
            headers={"kid": "test", "typ": typ},
        )

    return issue


def test_discover_authorization_and_list_tools(oauth, monkeypatch):
    monkeypatch.setattr(
        "jobhunter_mcp.server.JobHunterClient.request", lambda *args, **kwargs: {"ok": True}
    )
    app = http_app()

    async def exercise():
        async with lifespan(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app)
        ) as client:
            challenge = await client.get(URL)
            assert challenge.status_code == 401
            assert f'resource_metadata="{METADATA}"' in challenge.headers["www-authenticate"]
            metadata = (await client.get(METADATA)).json()
            assert metadata["resource"] == URL
            assert metadata["authorization_servers"] == [ISSUER]
            assert metadata["scopes_supported"] == ["jobs/use"]
            for name in ("desktop", "cli", "web", "editor"):
                client.headers["Authorization"] = "Bearer " + oauth(client_id=name)
                async with streamable_http_client(URL, http_client=client) as (read, write, _):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        client.headers["Authorization"] = "Bearer " + oauth(
                            client_id=name, jti="refreshed"
                        )
                        assert "get_stats" in {t.name for t in (await session.list_tools()).tools}
                        assert not (await session.call_tool("get_stats", {})).isError

    asyncio.run(asyncio.wait_for(exercise(), timeout=10))


def test_reject_unauthorized_tokens(oauth):
    app = http_app()
    wrong_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as client:
            duplicate = [("Authorization", "Bearer " + oauth())] * 2
            assert (await client.get(URL, headers=duplicate)).status_code == 400
            for token in (
                "malformed",
                oauth(key=wrong_key),
                oauth(iss=ISSUER + "-other"),
                oauth(aud="other"),
                oauth(aud=None, jti="refreshed"),
                oauth(exp=1),
                oauth(exp=None),
                oauth(token_use="id"),
                oauth(token_use=None),
                oauth(client_id="unapproved"),
                oauth(sub="other"),
                oauth(client_id=None),
                oauth(scope=[]),
            ):
                response = await client.post(
                    URL, headers={"Authorization": "Bearer " + token}, json={}
                )
                assert response.status_code == 401
                assert METADATA in response.headers["www-authenticate"]
                assert token not in response.text
            denied = await client.get(
                URL, headers={"Authorization": "Bearer " + oauth(scope="openid")}
            )
            assert denied.status_code == 403
            assert METADATA in denied.headers["www-authenticate"]

    asyncio.run(exercise())


@pytest.mark.parametrize(
    "name,value",
    [
        ("MCP_AUTH_TOKEN", "ambiguous"),
        ("MCP_OAUTH_SCOPE", ""),
        ("MCP_OAUTH_CLIENT_IDS", "*"),
        ("MCP_OAUTH_JWKS_URL", "http://issuer.example.org/keys"),
        ("MCP_OAUTH_RESOURCE_URL", "https://other.example.org/mcp"),
    ],
)
def test_ambiguous_configuration_stops_startup(oauth, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError):
        http_app()


def test_preserve_local_access(monkeypatch):
    monkeypatch.delenv("MCP_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("MCP_ALLOWED_HOSTS", raising=False)
    monkeypatch.delenv("MCP_ALLOWED_ORIGINS", raising=False)
    app = http_app()

    async def exercise():
        async with lifespan(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app)
        ) as client:
            async with streamable_http_client("http://localhost/mcp", http_client=client) as (
                read,
                write,
                _,
            ):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    assert (await session.list_tools()).tools

    asyncio.run(asyncio.wait_for(exercise(), timeout=10))


def test_key_service_unavailable(oauth, monkeypatch):
    def unavailable(self):
        raise jwt.PyJWKClientError("unavailable")

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", unavailable)

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=http_app())) as client:
            response = await client.get(URL, headers={"Authorization": "Bearer " + oauth()})
            assert response.status_code == 401
            assert METADATA in response.headers["www-authenticate"]

    asyncio.run(exercise())


def test_rfc9068_and_host_checks(oauth):
    app = http_app()

    async def exercise():
        async with lifespan(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app)
        ) as client:
            client.headers["Authorization"] = "Bearer " + oauth(token_use=None, typ="at+jwt")
            assert (
                await client.post(URL, headers={"Host": "other.example.org"}, json={})
            ).status_code == 421
            assert (
                await client.post(URL, headers={"Origin": "https://other.example.org"}, json={})
            ).status_code == 403

    asyncio.run(exercise())


def test_issuer_must_match_discovery_exactly(oauth, monkeypatch):
    monkeypatch.setenv("MCP_OAUTH_ISSUER", "https://issuer.example.org")
    with pytest.raises(RuntimeError, match="MCP_OAUTH_ISSUER"):
        http_app()
    monkeypatch.setenv("MCP_OAUTH_ISSUER", "https://issuer.example.org/")
    app = http_app()

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as client:
            issuer = (await client.get(METADATA)).json()["authorization_servers"][0]
            assert issuer == "https://issuer.example.org/"
            result = await client.get(
                URL, headers={"Authorization": "Bearer " + oauth(iss=issuer, scope="other")}
            )
            assert result.status_code == 403

    asyncio.run(exercise())


@pytest.mark.parametrize("suffix", ["?", "#"])
def test_empty_query_and_fragment_are_rejected(oauth, monkeypatch, suffix):
    monkeypatch.setenv("MCP_OAUTH_RESOURCE_URL", URL + suffix)
    with pytest.raises(RuntimeError, match="HTTPS"):
        http_app()


def test_invalid_endpoint_does_not_log_credentials(oauth, monkeypatch, capsys):
    marker = secrets.token_hex(12)
    monkeypatch.setenv(
        "MCP_OAUTH_JWKS_URL", f"https://user:{marker}@issuer.example.org:invalid/keys"
    )
    with pytest.raises(RuntimeError, match="Invalid OAuth endpoint") as error:
        http_app()
    traceback.print_exception(error.value)
    assert marker not in capsys.readouterr().err
