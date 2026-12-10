## Why

Job search returns nothing on a fresh install. JSearch retired `GET /search`, so every search fails with `404 Not Found`, and no postings reach the database. The replacement endpoint, `/search-v2`, also changes the response shape, so only changing the URL is not enough. The Docker container also never received `JWT_SECRET_KEY`, so logins there were signed with a default string from the source.

## What Changes

- `JOB_SEARCH_URL` points at `https://jsearch.p.rapidapi.com/search-v2`.
- `search_jobs` reads the job list from `data.jobs` and still accepts a plain list in `data`.
- `docker-compose.yml` passes the local settings file to the container with `env_file`.
- A unit test covers the URL and both response shapes.
- `docs/architecture/c4.md` names the new endpoint.

## Impact

- Affected: `jobhunter/config.py`, `jobhunter/extract.py`, `docker-compose.yml`, `tests/test_search_v2.py`, `docs/architecture/c4.md`.
- Not covered: `/search-v2` pages with a `cursor`, so `page` may not advance. Needs a separate change.
- ADR 0004 still names `/search`; accepted ADRs are not edited, so this change supersedes that line.
