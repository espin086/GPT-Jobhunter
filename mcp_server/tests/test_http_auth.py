import asyncio
import secrets

import httpx
import pytest
from jobhunter_mcp.server import http_app
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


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
        from contextlib import asynccontextmanager

        from anyio import create_memory_object_stream, create_task_group

        @asynccontextmanager
        async def lifespan():
            sender, receiver = create_memory_object_stream(1)
            events, responses = create_memory_object_stream(1)
            async with create_task_group() as group:
                group.start_soon(app, {"type": "lifespan"}, receiver.receive, events.send)
                await sender.send({"type": "lifespan.startup"})
                assert (await responses.receive())["type"] == "lifespan.startup.complete"
                yield
                await sender.send({"type": "lifespan.shutdown"})
                assert (await responses.receive())["type"] == "lifespan.shutdown.complete"

        url = "https://tools.example.org/mcp"
        async with lifespan(), httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as client:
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
