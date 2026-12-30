# Runbook 02: deploy with Docker

**Goal:** the app running in one container that restarts by itself, and no data lost when
you update or stop it. The second half matters most: the container has no persistent
volume, so the commands that stop or rebuild it also delete every account, resume and
posting. Time: about 10 minutes for the first build.
Prerequisites: Docker, and a `.env` from [runbook 03](03-api-keys-and-secrets.md) with
`JWT_SECRET_KEY` set.

This runbook was written from the `Dockerfile`, the `Makefile` and `docker-compose.yml` on
2026-11-27. The image could not be built on the machine it was written on, because the pull
of `python:3.11-slim` timed out twice, so these steps have not been run end to end. The
backend calls in "Check it" were run against a local, non-Docker backend.

## What you get

| Piece | Value |
|---|---|
| Image | `gpt-jobhunter:latest`, from `python:3.11-slim` |
| Container | `gpt-jobhunter`, `--restart unless-stopped` |
| Processes | `uvicorn` on 8000 and `streamlit` on 8501, both under supervisord |
| Database | `/app/jobhunter/all_jobs.db`, inside the container, no volume |
| Logs | `/var/log/supervisor/` inside the container |
| Secrets | Read from `.env` with `--env-file` when the container is created |

## Deploy

```bash
make prod
```

It runs two targets:

1. `make docker-build` removes the old image, builds a new one, and checks that `.env` is
   not inside it.
2. `make docker-run` **removes any existing `gpt-jobhunter` container**, then starts a new
   one with both ports published.

On a first deploy there is nothing to lose. On every later deploy, do the backup below
first.

## Check it

```bash
docker ps --filter name=gpt-jobhunter        # STATUS should reach "healthy"
curl -s http://localhost:8000/health         # {"status":"healthy",...}
curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8501/   # 200
```

Then open <http://localhost:8501> and register.

## Back up before you stop, update or clean

These commands remove the container, and the database with it:

| Command | Removes the container |
|---|---|
| `make prod` | Yes, then starts a new empty one |
| `make docker-run` | Yes, then starts a new empty one |
| `make stop` | Yes |
| `make docker-clean` | Yes, and the image |
| `docker restart gpt-jobhunter` | No. Data is kept |

Copy the database out first:

```bash
docker cp gpt-jobhunter:/app/jobhunter/all_jobs.db ./all_jobs.backup.db
```

## Update to a new version without losing data

```bash
git pull
docker cp gpt-jobhunter:/app/jobhunter/all_jobs.db ./all_jobs.backup.db   # 1. back up
make prod                                                                  # 2. rebuild and replace
docker cp ./all_jobs.backup.db gpt-jobhunter:/app/jobhunter/all_jobs.db   # 3. put the data back
docker restart gpt-jobhunter                                               # 4. reopen the file
```

Then run "Check it" again and sign in with an existing account to confirm the data came
back. New columns are added at startup by the backend, so an older database file is
brought forward when the container restarts.

## Read the logs

supervisord sends each program's output to a file, so the app's log lines are not in
`docker logs gpt-jobhunter`. Read the files:

```bash
docker exec gpt-jobhunter tail -n 100 /var/log/supervisor/backend.err.log
docker exec gpt-jobhunter tail -n 100 /var/log/supervisor/frontend.out.log
```

Local development logs can contain password reset tokens
([runbook 03](03-api-keys-and-secrets.md)). Do not share it unedited.

## Change a secret

`docker restart` does not re-read `.env`. Edit `.env`, back up the database, run
`make docker-run`, restore the database, then `docker restart gpt-jobhunter`.

## Docker Compose: data on a volume, plus the MCP server

`docker-compose.yml` is the deployment to use when you want the data to outlive the
container, or want AI agents to drive the app. Unlike `make prod`, it keeps the database on
a named volume, so `docker compose down`, rebuilds and upgrades keep every account, resume,
posting and tracked job. Checked end to end on 2026-12-10: register, save a resume through
the MCP server, `docker compose down`, `up --force-recreate`, and the resume was still there.

| Piece | Value |
|---|---|
| Services | `gpt-jobhunter` (backend 8000, UI 8501) and `mcp` (MCP server 8765) |
| Ports | Bound to `127.0.0.1` only |
| Database | `/app/dbdata/all_jobs.db` on the `jobhunter-db` volume (`DATABASE_PATH`) |
| Secrets | `OPENAI_API_KEY`, `RAPID_API_KEY`, `JWT_SECRET_KEY`, `JOBHUNTER_USERNAME`, `JOBHUNTER_PASSWORD` from `.env` (read when the file exists) |

```bash
docker compose up -d --build       # start or update
docker compose ps                  # gpt-jobhunter "healthy", mcp "Up"
docker compose logs mcp            # MCP server log; the app's logs are in the supervisor files above
docker compose down                # stop; the volume and the data stay
```

`docker compose down -v` deletes the volume and every account with it. Back up first:

```bash
docker compose cp gpt-jobhunter:/app/dbdata/all_jobs.db ./all_jobs.backup.db
```

Connecting Claude Code, Claude Desktop or Codex: [mcp_server/README.md](../../mcp_server/README.md)
and [runbook 08](08-mcp-server.md).

### Moving from an older Compose setup

Compose files from before [issue #198: Job search fails: JSearch retired /search, now /search-v2](https://github.com/espin086/GPT-Jobhunter/issues/198)
kept the database inside the container, at `/app/jobhunter/all_jobs.db`. If your Compose file
already has the `jobhunter-db` volume, there is nothing to move. Copy it out before you rebuild, or it is lost with the old
container:

```bash
docker compose cp gpt-jobhunter:/app/jobhunter/all_jobs.db ./all_jobs.backup.db   # old container, still running
git pull
docker compose up -d --build                                                       # new containers, empty volume
docker compose cp ./all_jobs.backup.db gpt-jobhunter:/app/dbdata/all_jobs.db
docker compose restart gpt-jobhunter
```

Sign in with an existing account to confirm the data came across. These steps were run on
2026-12-10: an account and resume created under the old Compose file were there after the
switch, and the MCP server signed in as that account.

## Before exposing it beyond your own machine

The defaults suit a laptop. On a shared or public host, each of these is open today
([Known gaps](../architecture/c4.md#known-gaps)):

- Port 8000 serves `/jobs/search`, `/jobs`, `/stats` and `/initialize` without a token.
  Publish only 8501, or put both behind a proxy that requires sign-in.
- Limit CORS_ALLOWED_ORIGINS to the UI and set ALLOW_REGISTRATION=false.
- Scores and dismissed postings are shared by all accounts.
- There is no TLS. Terminate it in a reverse proxy.

## If it fails

| Symptom | Likely cause | Fix |
|---|---|---|
| `make docker-build` stops with a `.env` message | No `.env` in the repository root | [Runbook 03](03-api-keys-and-secrets.md) |
| Build fails pulling `python:3.11-slim` | Registry not reachable | Check the network and `docker pull python:3.11-slim`, then retry |
| Container exits at once | Table creation failed in `/app/start.sh` | `docker logs gpt-jobhunter` shows the Python error |
| STATUS stays "unhealthy" | One of the two ports is not answering; the health check needs both | Read both log files above |
| Port already allocated | A local `make dev` holds 8000 or 8501 | Stop the local processes, then `make docker-run` |
| All accounts gone after an update | The container was replaced without a restore | Restore from your last `all_jobs.backup.db` |
| Searches fail with a key error though `.env` is right | Container created before `.env` was edited | "Change a secret" above |

## Hosted releases

Main builds GHCR images tagged with the commit SHA. Protected version tags
such as v1.0.0 are eligible for promotion. Check the image workflow summary
for the app and MCP digest references. Native ARM64 and AMD64 builds must
pass the app health and owner login check before publication.

Keep INFRA_REPOSITORY unset until the receiving jobhunter-release.yml workflow
exists on the infrastructure repository's main branch. Set it to the owner/repo
and supply INFRA_REQUEST_TOKEN with permission to dispatch that workflow.
Use a repository-scoped installation token and refresh before release. Protect
version tags and restrict who may push them. Without the token, publishing
does not request a deployment. Verify anonymous pulls after changing package
visibility (#205). Dispatch sends only app_digest and mcp_digest. Check for
the resulting infrastructure PR and approve the saved plan separately.
To roll back, request the previous verified pair in the infrastructure repo.
Do not start a second writer against the same database.

### GitHub release v.0.7.0

The push to main that adds `releases/v.0.7.0.md` requests this release once.
After publishing both image indexes, the image workflow waits for the backend,
MCP, hygiene and secret checks for the same commit. It publishes a GitHub
release targeting that commit with the two immutable image references.
Changes to existing notes and ordinary pushes do not trigger another release.

If a check fails, resolve it before publication. For a transient failure,
rerun the failed check, then rerun the failed jobs in the original image
workflow. Never move an existing tag. Verify the tag and both image digests
against the workflow summary. This step neither publishes to PyPI nor requests
an AWS rollout. Run `bash scripts/test-github-release.sh` to test the gate offline.
