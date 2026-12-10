# 0007. JSearch `/search-v2` and a Docker volume for the database

**Status:** accepted · **In the code since:** 2026-12-10 · **Supersedes:** the endpoint in
[0004](0004-jsearch-as-the-job-source-with-file-staged-etl.md), and the "no volume" part of
[0006](0006-one-container-two-processes.md) for `docker compose`

## Context

JSearch retired `GET /search`. Every search then failed with `404 Not Found`, so a fresh
install could not find a single posting. The replacement, `/search-v2`, returns
`data.jobs` plus a `cursor`, where the old endpoint returned a list in `data`.

Separately, `docker-compose.yml` mounted `./all_jobs.db` and `./data` to paths the app never
writes to, so the database lived only inside the container and a rebuild deleted every
account, resume and posting. It also never passed `JWT_SECRET_KEY`.

## Decision

1. Searches call `https://jsearch.p.rapidapi.com/search-v2` and read the list from
   `data.jobs`. A plain list in `data` is still accepted.
2. `config.DATABASE` honors a `DATABASE_PATH` environment variable and falls back to
   `jobhunter/all_jobs.db`. Compose sets it to `/app/dbdata/all_jobs.db` and mounts the
   named volume `jobhunter-db` there.
3. Compose reads `.env` when it exists, so the secrets reach the container.

## Options considered

- **Bind-mount a host file over `jobhunter/all_jobs.db`.** Docker creates a directory when
  the host file is missing, and the file sits inside the package folder. Rejected.
- **Keep the database in the image and back it up by hand** (runbook 02, `make prod`).
  Still the case for `make prod`; not acceptable for Compose.

## Consequences

- Searches work again. `page=2` returns different postings (0 of 10 overlap with page 1,
  checked 2026-12-10), so the existing paging loop stays.
- `docker compose down` keeps data; `docker compose down -v` deletes it.
- A database that already lives inside an older container is not moved to the volume.

## Revisit when

JSearch changes the endpoint again, or `make prod` gets the same volume.
