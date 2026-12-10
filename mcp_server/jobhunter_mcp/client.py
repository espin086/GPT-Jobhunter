"""HTTP client for the GPT Job Hunter backend.

The MCP server holds no business logic of its own. Every tool is one call to the
FastAPI backend, made as one Job Hunter user, so the backend's per-user scoping
(resumes, tracked jobs) applies to the agent exactly as it does to the web UI.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any, Optional

import httpx

DEFAULT_API_URL = "http://localhost:8000"
# A job search calls JSearch and OpenAI for every title, so it can take minutes.
DEFAULT_TIMEOUT_SECONDS = 600.0

# The only backend calls this layer may make. Agents must never delete or overwrite
# data, so nothing here deletes (no DELETE route, no /jobs/pass, which hides a job for
# every user with no way back) or replaces existing content (no PUT /resumes/{name}).
# Every request is checked against this list before it is sent, so a new tool that
# reaches for another route fails instead of quietly widening what agents can do.
ALLOWED_ROUTES = (
    ("POST", r"/auth/login"),
    ("GET", r"/health"),
    ("GET", r"/stats"),
    ("POST", r"/jobs/search"),
    ("GET", r"/jobs"),
    ("GET", r"/jobs/count"),
    ("GET", r"/resumes"),
    ("GET", r"/resumes/[^/]+"),
    ("POST", r"/resumes/upload"),
    ("POST", r"/resumes/suggest-job-titles"),
    ("POST", r"/resumes/optimize"),
    ("POST", r"/similarity/update"),
    ("POST", r"/jobs/save"),
    ("GET", r"/jobs/tracked"),
    ("PUT", r"/jobs/tracked/\d+/status"),
    ("POST", r"/onboarding/process"),
)


class JobHunterError(RuntimeError):
    """The backend refused or failed a request. The message is safe to show an agent."""


class ForbiddenRouteError(JobHunterError):
    """A tool tried a backend call outside ALLOWED_ROUTES."""


def check_route(method: str, path: str) -> None:
    method = method.upper()
    if not any(
        method == allowed_method and re.fullmatch(pattern, path)
        for allowed_method, pattern in ALLOWED_ROUTES
    ):
        raise ForbiddenRouteError(
            f"{method} {path} is not allowed: the Job Hunter MCP server never deletes "
            "or overwrites data. Do that in the web UI."
        )


@dataclass(frozen=True)
class Settings:
    api_url: str
    username: Optional[str]
    password: Optional[str]
    timeout: float

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            api_url=os.environ.get("JOBHUNTER_API_URL", DEFAULT_API_URL).rstrip("/"),
            username=os.environ.get("JOBHUNTER_USERNAME") or None,
            password=os.environ.get("JOBHUNTER_PASSWORD") or None,
            timeout=float(os.environ.get("JOBHUNTER_TIMEOUT", DEFAULT_TIMEOUT_SECONDS)),
        )


class JobHunterClient:
    """Logs in once, keeps the JWT, and logs in again when the token expires."""

    def __init__(self, settings: Settings, http: Optional[httpx.Client] = None):
        self.settings = settings
        self._http = http or httpx.Client(
            base_url=settings.api_url, timeout=settings.timeout
        )
        self._token: Optional[str] = None

    def _login(self) -> str:
        if not (self.settings.username and self.settings.password):
            raise JobHunterError(
                "JOBHUNTER_USERNAME and JOBHUNTER_PASSWORD are not set. Create an account in "
                "the web UI (http://localhost:8501), then set both for the MCP server."
            )
        response = self._http.post(
            "/auth/login",
            json={
                "username_or_email": self.settings.username,
                "password": self.settings.password,
            },
        )
        if response.status_code != 200:
            raise JobHunterError(
                f"Login to {self.settings.api_url} as {self.settings.username!r} failed "
                f"({response.status_code}): {_detail(response)}"
            )
        self._token = response.json()["access_token"]
        return self._token

    def request(
        self,
        method: str,
        path: str,
        *,
        auth: bool = True,
        json: Any = None,
        params: Optional[dict[str, Any]] = None,
    ) -> Any:
        """Send one request and return the decoded JSON body."""
        check_route(method, path)
        if params:
            params = {key: value for key, value in params.items() if value is not None}
        try:
            response = self._send(method, path, auth, json, params)
            if auth and response.status_code == 401:
                self._token = None  # expired or revoked: log in again, once
                response = self._send(method, path, auth, json, params)
        except httpx.TransportError as exc:
            raise JobHunterError(
                f"Cannot reach the Job Hunter backend at {self.settings.api_url}: {exc}. "
                "Is it running? (docker compose up -d, or make dev)"
            ) from exc
        if response.status_code >= 400:
            raise JobHunterError(
                f"{method} {path} failed ({response.status_code}): {_detail(response)}"
            )
        return response.json()

    def change(self, method: str, path: str, **kwargs: Any) -> Any:
        """Send a write that must take effect.

        The tracker routes answer 200 with {"success": false, "message": ...} when nothing
        changed (an unknown job, a job not on your tracker). Report that as a failure.
        A search with no results also says success false, so only use this for writes.
        """
        body = self.request(method, path, **kwargs)
        if isinstance(body, dict) and body.get("success") is False:
            raise JobHunterError(
                f"{method} {path} did not succeed: {body.get('message') or body}"
            )
        return body

    def _send(self, method, path, auth, json, params) -> httpx.Response:
        headers = {}
        if auth:
            headers["Authorization"] = f"Bearer {self._token or self._login()}"
        return self._http.request(
            method, path, json=json, params=params, headers=headers
        )


def _detail(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:300]
    if isinstance(body, dict) and "detail" in body:
        return str(body["detail"])
    return str(body)[:300]
