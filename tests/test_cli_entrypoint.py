from unittest.mock import patch

import pytest

from jobhunter import cli


def test_console_entry_point_runs_the_existing_search():
    with patch.object(cli, "run_search") as search, patch.object(
        cli.file_handler, "delete_local"
    ) as cleanup:
        cli.main(["Data Engineer, ML Engineer"])
    search.assert_called_once_with(["Data Engineer", "ML Engineer"])
    cleanup.assert_called_once_with()


def test_help_does_not_run_search_or_cleanup(capsys):
    with patch.object(cli, "run_search") as search, patch.object(
        cli.file_handler, "delete_local"
    ) as cleanup, pytest.raises(SystemExit) as result:
        cli.main(["--help"])
    assert result.value.code == 0
    assert "job_titles" in capsys.readouterr().out
    search.assert_not_called()
    cleanup.assert_not_called()
