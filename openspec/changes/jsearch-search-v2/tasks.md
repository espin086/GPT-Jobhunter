## 1. Endpoint

- [x] 1.1 Point `JOB_SEARCH_URL` at `/search-v2`
- [x] 1.2 Read the job list from `data.jobs`, keep accepting a plain list
- [x] 1.3 Unit test for the URL and both response shapes

## 2. Docker

- [x] 2.1 Add `env_file` to `docker-compose.yml`
- [x] 2.2 Rebuild, then a search, resume upload and similarity update succeed in the container

## 3. Persistence

- [x] 3.1 `DATABASE_PATH` env override in `config.py`
- [x] 3.2 Named volume `jobhunter-db` mounted at `/app/dbdata`; dead mounts removed
- [x] 3.3 A user created before a container recreate can still log in after it

## 4. Docs

- [x] 4.1 Update the endpoint in `docs/architecture/c4.md`
- [x] 4.2 ADR 0007 supersedes the endpoint in ADR 0004; runbook 02 describes the Compose volume
