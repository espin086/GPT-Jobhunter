import asyncio
from unittest.mock import Mock, patch

import pytest
import requests

from jobhunter import config, extract, jsearch


def reply(status=429, jobs=None, retry_after=None):
    response = Mock(status_code=status, headers={}, text="")
    if retry_after:
        response.headers["Retry-After"] = retry_after
    response.json.return_value = {"data": {"jobs": jobs}}
    return response


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    monkeypatch.setenv("RAPID_API_KEY", "test")
    monkeypatch.setattr(extract, "RAPID_API_KEY", "test")
    monkeypatch.setattr(config, "RAW_DATA_PATH", tmp_path / "raw")
    monkeypatch.setattr(config, "PROCESSED_DATA_PATH", tmp_path / "processed")
    monkeypatch.setattr(jsearch, "_retry_at", 0)
    token = jsearch.rate_limited.set(False)
    with patch("time.sleep") as sleep:
        yield sleep
    jsearch.rate_limited.reset(token)


@pytest.mark.parametrize("entry", ["standalone", "extract"])
def test_bounded_retries_and_cooldown(entry):
    from jobhunter import search_jobs

    search = search_jobs.search_jobs if entry == "standalone" else extract.search_jobs
    with patch(
        "requests.get", side_effect=[reply()] * 4 + [reply(200, [{"job_id": "1"}])]
    ) as get:
        with pytest.raises(jsearch.RateLimited):
            search("engineer", delay=0)
        with pytest.raises(jsearch.RateLimited):
            search("other title", delay=0)
        assert get.call_count == 4
        with patch("time.monotonic", return_value=jsearch._retry_at + 1):
            assert search("engineer", delay=0)
        assert get.call_count == 5


def test_retry_after_then_success(offline):
    jobs = [{"job_id": "1"}]
    with patch("requests.get", side_effect=[reply(retry_after="12"), reply(200, jobs)]):
        assert extract.search_jobs("test", delay=0) == jobs
    offline.assert_called_once_with(12)


def test_non_http_error_containing_429_is_not_retried():
    with patch(
        "requests.get",
        side_effect=[requests.ConnectionError("port 4290"), AssertionError],
    ):
        with pytest.raises(requests.ConnectionError):
            extract.search_jobs("test", delay=0)


def test_no_fallback_after_long_retry_after():
    with patch("requests.get", side_effect=[reply(retry_after="120")]) as get:
        assert extract.extract(["engineer", "other"]) == 0
        assert jsearch.rate_limited.get()
        assert get.call_count == 1


def test_limit_during_fallback_stops_remaining_titles():
    with patch(
        "requests.get", side_effect=[reply(200, []), reply(retry_after="90")]
    ) as get:
        assert extract.extract(["senior software engineer", "other"]) == 0
        assert jsearch.rate_limited.get()
        assert get.call_count == 2


def test_api_keeps_first_page_and_reports_interrupted_search():
    from jobhunter.backend import api, services
    from jobhunter.backend.models import JobSearchRequest

    jobs = [{"job_id": "one"}]
    with (
        patch("requests.get", side_effect=[reply(200, jobs)] + [reply()] * 4) as get,
        patch.object(extract.file_handler, "save_data") as save,
        patch.object(
            api.job_search_service.file_handler,
            "import_job_data_from_dir",
            return_value=jobs,
        ),
        patch.object(services, "DataTransformer") as transform,
        patch.object(services, "load") as load,
        patch.object(services, "fetch_resumes_from_db", return_value=[]),
    ):
        result = asyncio.run(
            api.search_jobs(JobSearchRequest(job_titles=["engineer", "other"]))
        )
    assert result.success and result.rate_limited
    assert result.total_jobs_found == 1
    assert "RapidAPI" in result.message
    assert get.call_count == 5
    save.assert_called_once()
    transform.return_value.transform.assert_called_once()
    load.assert_called_once()


def test_recovery_clears_the_notice_for_the_next_search():
    with patch("requests.get", side_effect=[reply(retry_after="120")]) as get:
        assert extract.extract(["engineer"]) == 0
        assert extract.extract(["another title"]) == 0
        assert get.call_count == 1
    with (
        patch("time.monotonic", return_value=jsearch._retry_at + 1),
        patch("requests.get", return_value=reply(200, [{"job_id": "one"}])),
        patch.object(extract.file_handler, "save_data"),
        patch.object(config, "PAGES", 1),
    ):
        assert extract.extract(["engineer"]) == 1
        assert not jsearch.rate_limited.get()
