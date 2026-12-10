"""Tests for the Job Hunter MCP server, against a fake backend (no API keys, no network).

Each test drives the server through a real MCP client session, so it checks what an
agent sees: the tool list, the arguments each tool sends to the backend, and the errors.
"""

import json

import anyio
import httpx
import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from jobhunter_mcp.client import (
    ForbiddenRouteError,
    JobHunterClient,
    JobHunterError,
    Settings,
    check_route,
)
from jobhunter_mcp.server import build_server

SETTINGS = Settings(api_url="http://backend", username="jj", password="pw", timeout=5)
JOB = {
    "id": 7,
    "title": "ML Engineer",
    "company": "Acme",
    "resume_similarity": 0.83,
    "city": "Remote",
    "job_is_remote": "True",
    "description": "x" * 5000,
    "job_benefits": None,
}


class FakeBackend:
    """Records every request and answers like the FastAPI backend."""

    def __init__(self, resumes=("resume.txt",), expire_first_token=False):
        self.calls = []
        self.logins = 0
        self.resumes = list(resumes)
        self.expire_first_token = expire_first_token

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else None
        self.calls.append(
            (request.method, request.url.path, dict(request.url.params), body)
        )
        path = request.url.path

        if path == "/auth/login":
            if body["password"] != "pw":
                return httpx.Response(401, json={"detail": "Invalid credentials"})
            self.logins += 1
            return httpx.Response(200, json={"access_token": f"token-{self.logins}"})

        public = path in ("/health", "/stats", "/jobs", "/jobs/count", "/jobs/search")
        if not public:
            auth = request.headers.get("authorization")
            if auth is None or (self.expire_first_token and auth == "Bearer token-1"):
                return httpx.Response(401, json={"detail": "Token expired"})

        if path == "/jobs":
            return httpx.Response(
                200, json={"jobs": [JOB], "total_count": 1, "limit": 20, "offset": 0}
            )
        if path == "/resumes" and request.method == "GET":
            return httpx.Response(200, json={"resumes": self.resumes})
        if path == "/jobs/tracked":
            # The backend's real shape: the posting id is job_id, and there is no id.
            tracked = {
                "tracking_id": 3,
                "job_id": 7,
                "status": "apply",
                "title": "ML Engineer",
                "company": "Acme",
                "resume_similarity": 0.83,
            }
            return httpx.Response(200, json={"apply": [tracked], "rejected": []})
        if path == "/jobs/search" and body and body.get("job_titles") == ["nothing"]:
            return httpx.Response(
                200,
                json={
                    "success": False,
                    "message": "No jobs found",
                    "total_jobs_found": 0,
                },
            )
        if path == "/jobs/save" and body and body.get("job_id") == 404:
            return httpx.Response(
                200, json={"success": False, "message": "Job 404 not found"}
            )
        if path == "/resumes/missing":
            return httpx.Response(404, json={"detail": "Resume 'missing' not found"})
        return httpx.Response(200, json={"success": True, "path": path})


def make(backend: FakeBackend, settings: Settings = SETTINGS):
    http = httpx.Client(
        base_url=settings.api_url, transport=httpx.MockTransport(backend)
    )
    return build_server(JobHunterClient(settings, http=http))


def call(server, tool, arguments=None):
    async def run():
        async with create_connected_server_and_client_session(
            server._mcp_server
        ) as session:
            return await session.call_tool(tool, arguments or {})

    result = anyio.run(run)
    text = result.content[0].text if result.content else ""
    return result.isError, (text if result.isError else json.loads(text))


def test_lists_the_job_hunter_tools():
    async def run():
        async with create_connected_server_and_client_session(
            make(FakeBackend())._mcp_server
        ) as session:
            return {tool.name for tool in (await session.list_tools()).tools}

    assert anyio.run(run) == {
        "get_stats",
        "search_jobs",
        "list_jobs",
        "count_jobs",
        "list_resumes",
        "get_resume",
        "add_resume",
        "suggest_job_titles",
        "score_jobs",
        "optimize_resume",
        "save_job",
        "list_tracked_jobs",
        "move_job",
        "run_onboarding",
    }


def test_every_tool_says_whether_it_calls_a_paid_api():
    async def run():
        async with create_connected_server_and_client_session(
            make(FakeBackend())._mcp_server
        ) as session:
            return (await session.list_tools()).tools

    for tool in anyio.run(run):
        assert (
            "No outside calls" in tool.description or "(paid" in tool.description
        ), tool.name


def test_search_jobs_sends_the_backend_request_body():
    backend = FakeBackend()
    is_error, _ = call(
        make(backend),
        "search_jobs",
        {"job_titles": ["ML Engineer"], "location": "Los Angeles"},
    )

    assert not is_error
    assert backend.calls == [
        (
            "POST",
            "/jobs/search",
            {},
            {
                "job_titles": ["ML Engineer"],
                "location": "Los Angeles",
                "country": "us",
                "date_posted": "all",
            },
        )
    ]


def test_list_jobs_drops_unset_filters_and_trims_each_job():
    backend = FakeBackend()
    _, result = call(
        make(backend), "list_jobs", {"min_similarity": 0.5, "is_remote": True}
    )

    assert backend.calls[0][2] == {
        "min_similarity": "0.5",
        "is_remote": "true",
        "limit": "20",
        "offset": "0",
    }
    job = result["jobs"][0]
    assert job["id"] == 7 and job["resume_similarity"] == 0.83
    assert "description" not in job and "job_benefits" not in job


def test_list_jobs_caps_the_page_size():
    backend = FakeBackend()
    call(make(backend), "list_jobs", {"limit": 5000, "offset": -3})
    assert backend.calls[0][2]["limit"] == "50"
    assert backend.calls[0][2]["offset"] == "0"


def test_list_jobs_can_include_a_shortened_description():
    _, result = call(make(FakeBackend()), "list_jobs", {"include_description": True})
    assert len(result["jobs"][0]["description"]) == 1500


def test_user_tools_log_in_and_send_the_token():
    backend = FakeBackend()
    is_error, result = call(make(backend), "list_resumes")

    assert not is_error and result == {"resumes": ["resume.txt"]}
    assert backend.logins == 1
    assert [c[1] for c in backend.calls] == ["/auth/login", "/resumes"]


def test_expired_token_logs_in_again_once():
    backend = FakeBackend(expire_first_token=True)
    is_error, _ = call(make(backend), "list_resumes")

    assert not is_error
    assert backend.logins == 2
    assert [c[1] for c in backend.calls] == [
        "/auth/login",
        "/resumes",
        "/auth/login",
        "/resumes",
    ]


def test_add_resume_uploads_a_new_name():
    backend = FakeBackend(resumes=["old.txt"])
    is_error, _ = call(
        make(backend), "add_resume", {"resume_name": "new.txt", "content": "Python"}
    )

    assert not is_error
    assert backend.calls[-1] == (
        "POST",
        "/resumes/upload",
        {},
        {"filename": "new.txt", "content": "Python"},
    )


def test_add_resume_never_overwrites_an_existing_resume():
    backend = FakeBackend(resumes=["old.txt"])
    is_error, text = call(
        make(backend), "add_resume", {"resume_name": "old.txt", "content": "Go"}
    )

    assert is_error and "never overwrites" in text
    writes = [
        (m, p) for m, p, _, _ in backend.calls if m != "GET" and p != "/auth/login"
    ]
    assert writes == []


@pytest.mark.parametrize(
    "method, path",
    [
        ("DELETE", "/resumes/old.txt"),
        ("DELETE", "/jobs/tracked/7"),
        ("PUT", "/resumes/old.txt"),
        ("POST", "/jobs/pass"),
        ("POST", "/initialize"),
        ("POST", "/auth/register"),
    ],
)
def test_client_refuses_deletes_and_overwrites_before_sending(method, path):
    backend = FakeBackend()
    http = httpx.Client(
        base_url="http://backend", transport=httpx.MockTransport(backend)
    )
    client = JobHunterClient(SETTINGS, http=http)

    with pytest.raises(ForbiddenRouteError, match="never deletes or overwrites"):
        client.request(method, path)
    assert backend.calls == []


def test_no_tool_can_reach_a_route_outside_the_allowlist():
    """Call every tool; every request that reaches the backend must be allowed."""
    backend = FakeBackend(resumes=["resume.txt"])
    server = make(backend)
    arguments = {
        "get_stats": {},
        "search_jobs": {"job_titles": ["ML Engineer"]},
        "list_jobs": {},
        "count_jobs": {},
        "list_resumes": {},
        "get_resume": {"resume_name": "resume.txt"},
        "add_resume": {"resume_name": "new.txt", "content": "x"},
        "suggest_job_titles": {"resume_name": "resume.txt"},
        "score_jobs": {"resume_name": "resume.txt"},
        "optimize_resume": {"resume_name": "resume.txt"},
        "save_job": {"job_id": 7},
        "list_tracked_jobs": {},
        "move_job": {"job_id": 7, "status": "rejected"},
        "run_onboarding": {"resume_name": "resume.txt"},
    }

    async def tool_names():
        async with create_connected_server_and_client_session(
            server._mcp_server
        ) as session:
            return {tool.name for tool in (await session.list_tools()).tools}

    assert anyio.run(tool_names) == set(arguments)
    for tool, args in arguments.items():
        is_error, text = call(server, tool, args)
        assert not is_error, (tool, text)

    assert {m for m, _, _, _ in backend.calls} <= {"GET", "POST", "PUT"}
    for method, path, _, _ in backend.calls:
        check_route(method, path)  # raises if a tool went outside the allowlist


def test_move_job_rejects_an_unknown_status():
    backend = FakeBackend()
    is_error, _ = call(make(backend), "move_job", {"job_id": 7, "status": "hired"})

    assert is_error
    assert not any(p.startswith("/jobs/tracked") for _, p, _, _ in backend.calls)


def test_a_tracked_job_can_be_moved_by_the_id_it_is_listed_with():
    backend = FakeBackend()
    server = make(backend)
    _, tracked = call(server, "list_tracked_jobs")
    entry = tracked["apply"][0]
    assert entry["job_id"] == 7 and entry["status"] == "apply" and "id" not in entry
    assert tracked["rejected"] == []

    is_error, _ = call(
        server, "move_job", {"job_id": entry["job_id"], "status": "hr_screen"}
    )
    assert not is_error
    assert backend.calls[-1] == (
        "PUT",
        "/jobs/tracked/7/status",
        {},
        {"job_id": 7, "new_status": "hr_screen"},
    )


def test_save_job_adds_the_listed_job_to_the_tracker():
    backend = FakeBackend()
    server = make(backend)
    _, listed = call(server, "list_jobs")
    call(server, "save_job", {"job_id": listed["jobs"][0]["id"]})
    assert backend.calls[-1] == ("POST", "/jobs/save", {}, {"job_id": 7})


def test_backend_error_detail_reaches_the_agent():
    is_error, text = call(make(FakeBackend()), "get_resume", {"resume_name": "missing"})
    assert is_error
    assert "404" in text and "Resume 'missing' not found" in text


def test_wrong_password_says_which_account_failed():
    settings = Settings(
        api_url="http://backend", username="jj", password="wrong", timeout=5
    )
    is_error, text = call(make(FakeBackend(), settings), "list_resumes")
    assert is_error
    assert "'jj' failed (401)" in text


def test_missing_credentials_explain_what_to_set():
    settings = Settings(
        api_url="http://backend", username=None, password=None, timeout=5
    )
    is_error, text = call(make(FakeBackend(), settings), "list_resumes")
    assert is_error
    assert "JOBHUNTER_USERNAME" in text


def test_unreachable_backend_says_where_it_looked():
    def refuse(request):
        raise httpx.ConnectError("connection refused")

    http = httpx.Client(
        base_url="http://backend", transport=httpx.MockTransport(refuse)
    )
    client = JobHunterClient(SETTINGS, http=http)
    with pytest.raises(
        JobHunterError, match="Cannot reach the Job Hunter backend at http://backend"
    ):
        client.request("GET", "/health", auth=False)


def test_settings_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("JOBHUNTER_API_URL", "http://backend:8000/")
    monkeypatch.setenv("JOBHUNTER_USERNAME", "jj")
    monkeypatch.setenv("JOBHUNTER_PASSWORD", "secret")
    monkeypatch.delenv("JOBHUNTER_TIMEOUT", raising=False)

    settings = Settings.from_env()
    assert settings.api_url == "http://backend:8000"
    assert (settings.username, settings.password, settings.timeout) == (
        "jj",
        "secret",
        600.0,
    )


@pytest.mark.parametrize(
    ("headers", "refused"),
    [
        ({"Host": "evil.example:8765"}, True),
        ({"Host": "127.0.0.1:8765", "Origin": "http://evil.example"}, True),
        ({"Host": "127.0.0.1:8765"}, False),
        ({"Host": "localhost"}, False),
    ],
)
def test_http_transport_accepts_only_loopback_host_and_origin(headers, refused):
    from starlette.testclient import TestClient

    from jobhunter_mcp.server import LOOPBACK_ONLY

    server = build_server(
        client=JobHunterClient(SETTINGS),
        host="0.0.0.0",
        transport_security=LOOPBACK_ONLY,
    )
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "t", "version": "0"},
        },
    }
    with TestClient(
        server.streamable_http_app(), base_url="http://127.0.0.1:8765"
    ) as http:
        response = http.post(
            "/mcp",
            json=body,
            headers={"Accept": "application/json, text/event-stream", **headers},
        )
    assert (response.status_code in (403, 421)) is refused, response.status_code


def test_list_jobs_does_not_offer_a_resume_filter_the_backend_ignores():
    import asyncio

    async def schema():
        server = build_server(client=JobHunterClient(SETTINGS))
        tools = await server.list_tools()
        return next(t for t in tools if t.name == "list_jobs").inputSchema

    assert "resume_name" not in asyncio.run(schema())["properties"]


def test_get_resume_encodes_the_name_in_the_path():
    backend = FakeBackend()
    call(make(backend), "get_resume", {"resume_name": "C# Resume.txt"})
    raw = [c for c in backend.calls if c[1].startswith("/resumes/")]
    assert raw and raw[-1][1] == "/resumes/C# Resume.txt"


def test_a_tracker_call_the_backend_did_not_apply_is_an_error():
    is_error, text = call(make(FakeBackend()), "save_job", {"job_id": 404})
    assert is_error
    assert "Job 404 not found" in text


def test_a_search_with_no_results_is_not_an_error():
    is_error, data = call(
        make(FakeBackend()), "search_jobs", {"job_titles": ["nothing"]}
    )
    assert not is_error
    assert data["total_jobs_found"] == 0
