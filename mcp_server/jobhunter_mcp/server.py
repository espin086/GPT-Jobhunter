"""MCP server for GPT Job Hunter.

Lets an AI agent (Claude Code, Claude Desktop, Codex) search jobs, rank them
against a resume, improve the resume and track applications, by calling the Job
Hunter backend. Every tool is a thin wrapper over one backend endpoint.
"""

from __future__ import annotations

import argparse
import os
import secrets
from typing import Any, Literal, Optional
from urllib.parse import quote

import uvicorn
from jobhunter_mcp.client import JobHunterClient, JobHunterError, Settings
from jobhunter_mcp.oauth import oauth_settings
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import Response

INSTRUCTIONS = """\
GPT Job Hunter keeps a job database and scores each job against a resume (0 to 1).
Typical flow: add_resume -> suggest_job_titles -> search_jobs -> score_jobs ->
list_jobs (sorted by score) -> save_job -> move_job as the application progresses.
Each tool says whether it calls JSearch or OpenAI (paid); the others only read or write
the local database. Run search_jobs only when the user wants fresh jobs.
This server never deletes anything and never overwrites what the user entered: no tool
removes a resume, a job or a tracked job, and add_resume refuses a name that already
exists. Computed data is refreshed: search_jobs updates fetched postings, and score_jobs
and run_onboarding rewrite the match scores.
Point the user to the web UI for deleting, renaming or hiding.
"""

# Fields an agent needs to judge a job without reading the full posting.
JOB_SUMMARY_FIELDS = (
    "id",
    "title",
    "company",
    "resume_similarity",
    "city",
    "state",
    "country",
    "job_is_remote",
    "job_type",
    "salary_low",
    "salary_high",
    "salary_currency",
    "salary_period",
    "date",
    "job_apply_link",
)
DESCRIPTION_CHARS = 1500
MAX_PAGE_SIZE = 50

DatePosted = Literal["all", "today", "3days", "week", "month"]
TrackingStatus = Literal["apply", "hr_screen", "round_1", "round_2", "rejected"]


def _summarize(job: dict[str, Any], include_description: bool) -> dict[str, Any]:
    summary = {key: job.get(key) for key in JOB_SUMMARY_FIELDS if job.get(key) not in (None, "")}
    if include_description and job.get("description"):
        summary["description"] = job["description"][:DESCRIPTION_CHARS]
    return summary


TRACKED_FIELDS = (
    "job_id",
    "tracking_id",
    "status",
    "date_added",
    "date_updated",
    "notes",
)


def _summarize_tracked(job: dict[str, Any]) -> dict[str, Any]:
    summary = _summarize(job, False)
    summary.pop("id", None)  # tracked entries identify the posting by job_id
    summary.update({key: job[key] for key in TRACKED_FIELDS if job.get(key) not in (None, "")})
    return summary


LOOPBACK_ONLY = TransportSecuritySettings(
    enable_dns_rebinding_protection=True,
    allowed_hosts=[
        "127.0.0.1",
        "localhost",
        "[::1]",
        "127.0.0.1:*",
        "localhost:*",
        "[::1]:*",
    ],
    allowed_origins=[
        "http://127.0.0.1",
        "http://localhost",
        "http://[::1]",
        "http://127.0.0.1:*",
        "http://localhost:*",
        "http://[::1]:*",
    ],
)


def build_server(client: Optional[JobHunterClient] = None, **fastmcp_settings: Any) -> FastMCP:
    """Create the server. Tests pass a client wired to a fake backend."""
    api = client or JobHunterClient(Settings.from_env())
    mcp = FastMCP("gpt-jobhunter", instructions=INSTRUCTIONS, **fastmcp_settings)

    def job_filters(**filters: Any) -> dict[str, Any]:
        return {key: value for key, value in filters.items() if value is not None}

    @mcp.tool()
    def get_stats() -> dict[str, Any]:
        """Check that the backend is up and show how many jobs and resumes it holds. No outside calls."""
        return {
            "health": api.request("GET", "/health", auth=False),
            "stats": api.request("GET", "/stats", auth=False),
        }

    @mcp.tool()
    def search_jobs(
        job_titles: list[str],
        location: str = "",
        country: str = "us",
        date_posted: DatePosted = "all",
    ) -> dict[str, Any]:
        """Fetch new postings for each job title from JSearch and store them.

        Calls JSearch (paid, about three requests per title) and OpenAI embeddings,
        and can take a few minutes. Run score_jobs afterwards to rank the new jobs.
        """
        return api.request(
            "POST",
            "/jobs/search",
            auth=False,
            json={
                "job_titles": job_titles,
                "location": location,
                "country": country,
                "date_posted": date_posted,
            },
        )

    @mcp.tool()
    def list_jobs(
        min_similarity: float = 0.0,
        title: Optional[str] = None,
        company: Optional[str] = None,
        location: Optional[str] = None,
        job_type: Optional[str] = None,
        is_remote: Optional[bool] = None,
        min_salary: Optional[float] = None,
        max_salary: Optional[float] = None,
        limit: int = 20,
        offset: int = 0,
        include_description: bool = False,
    ) -> dict[str, Any]:
        """List stored jobs, best match first, with optional filters. No outside calls.

        The ranking is each job's current stored score: one score per job, shared by every
        account, rewritten by score_jobs and run_onboarding. Score the resume you care about
        right before listing.
        min_similarity is 0 to 1. limit is capped at 50; page with offset. Set
        include_description to read the first 1,500 characters of each posting.
        """
        result = api.request(
            "GET",
            "/jobs",
            auth=False,
            params=job_filters(
                min_similarity=min_similarity,
                title=title,
                company=company,
                location=location,
                job_type=job_type,
                is_remote=is_remote,
                min_salary=min_salary,
                max_salary=max_salary,
                limit=max(1, min(limit, MAX_PAGE_SIZE)),
                offset=max(0, offset),
            ),
        )
        return {
            "total_count": result.get("total_count"),
            "offset": result.get("offset"),
            "jobs": [_summarize(job, include_description) for job in result.get("jobs", [])],
        }

    @mcp.tool()
    def count_jobs(
        min_similarity: float = 0.0,
        title: Optional[str] = None,
        company: Optional[str] = None,
        location: Optional[str] = None,
        job_type: Optional[str] = None,
        is_remote: Optional[bool] = None,
        min_salary: Optional[float] = None,
        max_salary: Optional[float] = None,
    ) -> dict[str, Any]:
        """Count stored jobs that match the filters, without listing them. No outside calls."""
        return api.request(
            "GET",
            "/jobs/count",
            auth=False,
            params=job_filters(
                min_similarity=min_similarity,
                title=title,
                company=company,
                location=location,
                job_type=job_type,
                is_remote=is_remote,
                min_salary=min_salary,
                max_salary=max_salary,
            ),
        )

    @mcp.tool()
    def list_resumes() -> dict[str, Any]:
        """List the names of your saved resumes. No outside calls."""
        return api.request("GET", "/resumes")

    @mcp.tool()
    def get_resume(resume_name: str) -> dict[str, Any]:
        """Read the text of one saved resume. No outside calls."""
        return api.request("GET", f"/resumes/{quote(resume_name, safe='')}")

    @mcp.tool()
    def add_resume(resume_name: str, content: str) -> dict[str, Any]:
        """Save a new resume as plain text under a name not already used. No outside calls.

        Never replaces an existing resume: pick a new name (for example "resume-v2")
        to keep both versions.
        """
        existing = api.request("GET", "/resumes").get("resumes", [])
        if resume_name in existing:
            # The backend's upload overwrites on a name clash, so refuse before calling it.
            raise JobHunterError(
                f"A resume named {resume_name!r} already exists and this server never "
                "overwrites one. Save it under a new name, or edit it in the web UI."
            )
        return api.request(
            "POST",
            "/resumes/upload",
            json={"filename": resume_name, "content": content},
        )

    @mcp.tool()
    def suggest_job_titles(resume_name: str) -> dict[str, Any]:
        """Ask OpenAI which job titles fit a resume, to feed search_jobs. Calls OpenAI (paid)."""
        return api.request("POST", "/resumes/suggest-job-titles", json={"resume_name": resume_name})

    @mcp.tool()
    def score_jobs(resume_name: str) -> dict[str, Any]:
        """Score every stored job against a resume, so list_jobs ranks by fit. Calls OpenAI (paid)."""
        return api.request("POST", "/similarity/update", json={"resume_name": resume_name})

    @mcp.tool()
    def optimize_resume(
        resume_name: str,
        num_jobs: int = 20,
        min_similarity: float = 0.0,
        title: Optional[str] = None,
        location: Optional[str] = None,
        is_remote: Optional[bool] = None,
    ) -> dict[str, Any]:
        """Compare a resume with its best-matching jobs: missing keywords, suggested edits, ATS tips. Calls OpenAI (paid)."""
        return api.request(
            "POST",
            "/resumes/optimize",
            json=job_filters(
                resume_name=resume_name,
                num_jobs=num_jobs,
                min_similarity=min_similarity,
                title=title,
                location=location,
                is_remote=is_remote,
            ),
        )

    @mcp.tool()
    def save_job(job_id: int) -> dict[str, Any]:
        """Add a job (the id from list_jobs) to your application tracker with status 'apply'. No outside calls."""
        return api.change("POST", "/jobs/save", json={"job_id": job_id})

    @mcp.tool()
    def list_tracked_jobs() -> dict[str, Any]:
        """Show your tracked jobs grouped by status (apply, hr_screen, round_1, round_2, rejected).

        Each entry's job_id is the id move_job takes. No outside calls.
        """
        result = api.request("GET", "/jobs/tracked")
        return {
            status: ([_summarize_tracked(job) for job in jobs] if isinstance(jobs, list) else jobs)
            for status, jobs in result.items()
        }

    @mcp.tool()
    def move_job(job_id: int, status: TrackingStatus) -> dict[str, Any]:
        """Move a tracked job to another stage of the application process. No outside calls."""
        return api.change(
            "PUT",
            f"/jobs/tracked/{job_id}/status",
            json={"job_id": job_id, "new_status": status},
        )

    @mcp.tool()
    def run_onboarding(resume_name: str) -> dict[str, Any]:
        """One-shot setup for a saved resume: suggest titles, search jobs, score them, analyze the resume.

        Calls JSearch and OpenAI (paid) several times; it can take several minutes.
        """
        return api.request("POST", "/onboarding/process", json={"resume_name": resume_name})

    return mcp


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(prog="jobhunter-mcp", description=__doc__)
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http"],
        default="stdio",
        help="stdio for a client that launches the server; streamable-http to serve on a port",
    )
    parser.add_argument("--host", default="127.0.0.1", help="bind address for streamable-http")
    parser.add_argument("--port", type=int, default=8765, help="port for streamable-http")
    args = parser.parse_args(argv)

    if args.transport == "stdio":
        build_server().run(transport="stdio")
        return
    uvicorn.run(http_app(), host=args.host, port=args.port, access_log=False)


def http_app():
    """Authenticate before the SDK dispatches requests. Keep SDK host and origin checks."""

    def entries(name):
        return [v.strip() for v in os.getenv(name, "").split(",") if v.strip()]

    hosts = entries("MCP_ALLOWED_HOSTS")
    origins = entries("MCP_ALLOWED_ORIGINS")
    token = os.getenv("MCP_AUTH_TOKEN", "").strip()
    oauth = oauth_settings(hosts, token)
    if (hosts or origins) and not (token or oauth):
        raise RuntimeError(
            "Set MCP_AUTH_TOKEN or configure OAuth before extending MCP_ALLOWED_HOSTS or MCP_ALLOWED_ORIGINS"
        )
    if any("*" in v for v in hosts + origins):
        raise RuntimeError("Use explicit MCP hosts and origins")
    security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[*LOOPBACK_ONLY.allowed_hosts, *hosts],
        allowed_origins=[*LOOPBACK_ONLY.allowed_origins, *origins],
    )
    app = build_server(transport_security=security, **oauth).streamable_http_app()
    if not (token or oauth):
        return app
    expected = b"Bearer " + token.encode()

    async def authenticated(scope, receive, send):
        if scope["type"] == "http":
            headers = [v for k, v in scope["headers"] if k.lower() == b"authorization"]
            if oauth and len(headers) > 1:
                await Response(status_code=400)(scope, receive, send)
                return
            if token and (len(headers) != 1 or not secrets.compare_digest(headers[0], expected)):
                await Response(status_code=401, headers={"WWW-Authenticate": "Bearer"})(
                    scope, receive, send
                )
                return
        await app(scope, receive, send)

    return authenticated


if __name__ == "__main__":
    main()
