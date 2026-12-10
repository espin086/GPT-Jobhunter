"""DATABASE_PATH moves the database, so Docker can keep it on a volume."""

import importlib
from pathlib import Path

from jobhunter import config


def _reload_after(monkeypatch):
    monkeypatch.undo()
    importlib.reload(config)


def test_database_defaults_to_the_package_folder(monkeypatch):
    monkeypatch.delenv("DATABASE_PATH", raising=False)
    try:
        assert importlib.reload(config).DATABASE == str(
            Path(config.__file__).parent / "all_jobs.db"
        )
    finally:
        _reload_after(monkeypatch)


def test_database_path_comes_from_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "all_jobs.db"))
    try:
        assert importlib.reload(config).DATABASE == str(tmp_path / "all_jobs.db")
    finally:
        _reload_after(monkeypatch)
