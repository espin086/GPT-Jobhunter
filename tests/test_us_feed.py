import sqlite3
from unittest.mock import Mock

import pytest
import requests

from jobhunter import config, us_feed

JOB = {
    "title": "Engineer",
    "organization": "Example",
    "country": "US",
    "url": "https://example.org/jobs/42",
    "remote": True,
    "salary": {"min": 40, "max": 42, "currency": "USD", "period": "HOUR"},
}


@pytest.fixture
def feed(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "DATABASE", str(tmp_path / "jobs.db"))
    response = Mock()
    response.json.return_value = {"jobs": [JOB]}
    get = Mock(return_value=response)
    monkeypatch.setattr(requests, "get", get)
    return get


def test_preview_only_sends_title_and_limit(feed, capsys, tmp_path):
    us_feed.main(["security engineer"])
    feed.assert_called_once_with(
        us_feed.FEED_URL, params={"title": "security engineer", "limit": 10}, timeout=15
    )
    assert JOB["url"] in capsys.readouterr().out
    assert not (tmp_path / "jobs.db").exists()


def test_save_twice_keeps_one_posting_and_salary_units(feed, monkeypatch):
    embeddings = Mock(return_value=[None])
    monkeypatch.setattr(
        "jobhunter.textAnalysis.generate_gpt_embeddings_batch", embeddings
    )
    for _ in range(2):
        us_feed.main(["engineer", "--save"])
    with sqlite3.connect(config.DATABASE) as conn:
        rows = conn.execute(
            "SELECT company, title, job_apply_link, salary_low, salary_high, "
            "salary_period, job_is_remote FROM jobs_new"
        ).fetchall()
    assert rows == [("Example", "Engineer", JOB["url"], 40, 42, "HOUR", "Remote")]
    embeddings.assert_called_once()


def test_empty_result_does_not_write(feed, capsys, tmp_path):
    feed.return_value.json.return_value = {"jobs": []}
    us_feed.main(["engineer", "--save"])
    assert "No matches" in capsys.readouterr().out
    assert not (tmp_path / "jobs.db").exists()


def test_http_failure_is_not_an_empty_result(feed, tmp_path):
    feed.return_value.raise_for_status.side_effect = requests.HTTPError("429")
    with pytest.raises(SystemExit) as error:
        us_feed.main(["engineer", "--save"])
    assert error.value.code != 0
    assert not (tmp_path / "jobs.db").exists()
