"""The remote filter matches the values the importer stores.

The importer writes job_is_remote as "Remote" / "Not Remote"; rows from older imports
hold "Yes" / "No". Filtering on is_remote must find both.
"""

import sqlite3

import pytest

from jobhunter import config
from jobhunter.backend.models import JobFilterRequest
from jobhunter.backend.services import JobDataService, remote_values
from jobhunter.dataTransformer import DataTransformer

ROWS = [
    ("a", "Remote ML Engineer", "Remote"),
    ("b", "Onsite ML Engineer", "Not Remote"),
    ("c", "Legacy Remote Role", "Yes"),
    ("d", "Legacy Onsite Role", "No"),
]


@pytest.fixture
def jobs_db(tmp_path, monkeypatch):
    db = tmp_path / "jobs.db"
    monkeypatch.setattr(config, "DATABASE", str(db))
    conn = sqlite3.connect(db)
    conn.execute("""CREATE TABLE jobs_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT, primary_key TEXT UNIQUE, date TEXT,
            resume_similarity REAL DEFAULT 0, title TEXT, company TEXT, company_url TEXT,
            company_type TEXT, job_type TEXT, job_is_remote TEXT, job_apply_link TEXT,
            job_offer_expiration_date TEXT, salary_low REAL, salary_high REAL,
            salary_currency TEXT, salary_period TEXT, job_benefits TEXT, city TEXT,
            state TEXT, country TEXT, apply_options TEXT, required_skills TEXT,
            required_experience TEXT, required_education TEXT, description TEXT,
            highlights TEXT, embeddings TEXT, hidden INTEGER DEFAULT 0)""")
    conn.execute(
        "CREATE TABLE job_tracking (id INTEGER PRIMARY KEY, job_id INTEGER, user_id INTEGER, status TEXT)"
    )
    conn.executemany(
        "INSERT INTO jobs_new (primary_key, title, company, job_is_remote) VALUES (?, ?, 'Acme', ?)",
        ROWS,
    )
    conn.commit()
    conn.close()
    return db


def titles(is_remote):
    jobs, total = JobDataService().get_jobs(
        JobFilterRequest(is_remote=is_remote, limit=50)
    )
    assert total == len(jobs)
    return sorted(job.title for job in jobs)


def test_remote_filter_finds_imported_and_legacy_remote_jobs(jobs_db):
    assert titles(True) == ["Legacy Remote Role", "Remote ML Engineer"]


def test_onsite_filter_finds_imported_and_legacy_onsite_jobs(jobs_db):
    assert titles(False) == ["Legacy Onsite Role", "Onsite ML Engineer"]


def test_filter_values_match_what_the_importer_writes():
    transformer = DataTransformer.__new__(DataTransformer)
    transformer.data = [{"job_is_remote": True}, {"job_is_remote": False}]
    transformer.transform_job_is_remote()

    assert transformer.data[0]["job_is_remote"] in remote_values(True)
    assert transformer.data[1]["job_is_remote"] in remote_values(False)
