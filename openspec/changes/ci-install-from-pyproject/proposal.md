## Why

The build job fails at test collection on every run, on `main` and on pull requests, so no change can show a green check. It installs dependencies from `requirements.txt`, which the move to Poetry removed, so nltk, numpy, passlib and python-dotenv are missing. It also runs Python 3.10, while `pyproject.toml` requires >=3.11.

## What Changes

- The build job runs Python 3.11.
- The build job installs the app with `pip install .`, which reads the dependencies from `pyproject.toml`.

## Impact

- Affected: `.github/workflows/python_application.yml` only. No app code or test changes.
