"""search_jobs must call JSearch's /search-v2 and unwrap data["jobs"]."""

import os
from unittest.mock import MagicMock, patch

os.environ.setdefault("RAPID_API_KEY", "test-key")

from jobhunter import config, extract


def _response(payload, status=200):
    resp = MagicMock()
    resp.status_code = status
    resp.json.return_value = payload
    resp.raise_for_status.return_value = None
    return resp


def test_search_url_is_v2():
    assert config.JOB_SEARCH_URL.endswith("/search-v2")


def test_search_jobs_unwraps_v2_jobs_list():
    payload = {"data": {"jobs": [{"job_title": "A"}, {"job_title": "B"}], "cursor": "x"}}
    with patch.object(extract.requests, "get", return_value=_response(payload)):
        jobs = extract.search_jobs("data scientist", delay=0)
    assert [j["job_title"] for j in jobs] == ["A", "B"]


def test_search_jobs_still_accepts_a_plain_list():
    payload = {"data": [{"job_title": "A"}]}
    with patch.object(extract.requests, "get", return_value=_response(payload)):
        jobs = extract.search_jobs("data scientist", delay=0)
    assert jobs == [{"job_title": "A"}]


def test_database_path_env_overrides_default(monkeypatch):
    import importlib

    monkeypatch.setenv("DATABASE_PATH", "/app/dbdata/all_jobs.db")
    try:
        assert importlib.reload(config).DATABASE == "/app/dbdata/all_jobs.db"
    finally:
        monkeypatch.delenv("DATABASE_PATH")
        importlib.reload(config)
    assert config.DATABASE.endswith("jobhunter/all_jobs.db")
