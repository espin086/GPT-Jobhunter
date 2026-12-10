## Why

Job search returns nothing on a fresh install. JSearch retired `GET /search`, so every search fails with `404 Not Found`, and no postings reach the database. The replacement endpoint, `/search-v2`, also changes the response shape, so only changing the URL is not enough. The Docker container also never received `JWT_SECRET_KEY`, so logins there were signed with a default string from the source.

## What Changes

- `JOB_SEARCH_URL` points at `https://jsearch.p.rapidapi.com/search-v2`.
- `search_jobs` reads the job list from `data.jobs` and still accepts a plain list in `data`.
- `docker-compose.yml` passes the local settings file to the container with `env_file`.
- `DATABASE_PATH` can move the database, and Docker keeps it on a named volume. The old mounts (`./data`, `./all_jobs.db`) pointed at paths the app never uses, so a rebuild lost every user, resume and job.
- A unit test covers the URL, both response shapes and the database path override.
- `docs/architecture/c4.md` names the new endpoint.

## Impact

- Affected: `jobhunter/config.py`, `jobhunter/extract.py`, `docker-compose.yml`, `tests/test_search_v2.py`, `docs/architecture/c4.md`, `docs/decisions/` (0004, 0007, README), `docs/runbooks/02-deploy-with-docker.md`.
- Checked, no change needed: `page=2` on `/search-v2` returns different jobs (0 of 10 overlap with page 1).
- ADR 0007 supersedes the endpoint named in ADR 0004; runbook 02 is updated for the Compose volume.
