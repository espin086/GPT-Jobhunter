"""The guard that keeps generated data out of git (issue #175)."""

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_repo_hygiene", ROOT / "scripts" / "check_repo_hygiene.py"
)
hygiene = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hygiene)


@pytest.mark.parametrize(
    "path",
    [
        "temp/data/processed/jobs-1-2024-03-04_11-50-12-988904.json",
        "temp/resumes/resume.txt",
        "jobhunter/temp/data/raw/jobs-1.json",
        "data/processed/jobs.json",
        "jobhunter/all_jobs.db",
        "backup.sqlite3",
        ".env",
    ],
)
def test_generated_paths_are_refused(path):
    assert hygiene.forbidden(path)


@pytest.mark.parametrize(
    "path",
    [
        "jobhunter/config.py",
        "jobhunter/templates/resume.html",
        "tests/fixtures/jobs-sample.json",
        "docs/runbooks/06-database-backup-and-reset.md",
        ".env.example",
    ],
)
def test_source_paths_are_allowed(path):
    assert not hygiene.forbidden(path)


def test_oversized_file_is_refused():
    big = hygiene.MAX_FILE_BYTES + 1
    problems = hygiene.find_problems(["a.png"], {"a.png": big}, check_total=False)
    assert len(problems) == 1 and "limit per file" in problems[0]


def test_tree_budget_is_checked_only_for_the_whole_tree():
    paths = [f"f{i}.py" for i in range(6)]
    sizes = {p: 900_000 for p in paths}
    assert hygiene.find_problems(paths, sizes, check_total=False) == []
    assert "budget" in hygiene.find_problems(paths, sizes, check_total=True)[0]


@pytest.mark.skipif(
    shutil.which("git") is None or not (ROOT / ".git").exists(),
    reason="needs a git checkout",
)
def test_current_tree_is_clean():
    result = subprocess.run(
        [sys.executable, "scripts/check_repo_hygiene.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
