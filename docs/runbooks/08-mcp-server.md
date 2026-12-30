# Runbook 08: run the MCP server for AI agents

**Goal:** Claude Code, Claude Desktop or Codex can search, score and track jobs through
GPT Job Hunter, and keep working after restarts and updates. The MCP server is a separate
small service that signs in to the backend as one Job Hunter account; if that sign-in
breaks, every account-scoped tool fails, so most of this runbook is about the account.
Time: about 10 minutes the first time.

Setup and the client commands are in [mcp_server/README.md](../../mcp_server/README.md).
This page covers running it. Written and checked on 2026-12-10 against Docker Compose, the
Claude Code CLI and the Codex CLI: both clients listed the tools and called
`list_resumes` through `http://127.0.0.1:8765/mcp`.

## What you get

| Piece | Value |
|---|---|
| Service | `mcp` in `docker-compose.yml`, image built from `mcp_server/Dockerfile` |
| Endpoint | `http://127.0.0.1:8765/mcp` (streamable HTTP), this machine only |
| Signs in as | `JOBHUNTER_USERNAME` / `JOBHUNTER_PASSWORD` from `.env` |
| Talks to | `http://gpt-jobhunter:8000`, the backend container |
| State | None. Logs in again when its token expires; all data is in the backend's database |

## Start, update, stop

```bash
docker compose up -d --build      # start, or rebuild after git pull
docker compose up -d mcp          # after changing JOBHUNTER_USERNAME or JOBHUNTER_PASSWORD in .env
docker compose logs -f mcp        # one line per tool call and backend request
docker compose stop mcp           # agents lose the tools; the app keeps running
```

`docker compose restart mcp` keeps the container's old environment, so it does not pick up
a changed `.env`. `docker compose up -d mcp` recreates the container with the new values.

## Check it

```bash
docker compose ps                                       # mcp "Up", gpt-jobhunter "healthy"
claude mcp list                                         # jobhunter: ... Connected
codex mcp get jobhunter                                 # enabled: true, the URL above
```

Then ask the agent to "use jobhunter to list my resumes". An empty list on a new account
is correct; an error is not.

## Change the account or its password

1. Change the password in the web UI, or register the new account there.
2. Put the new values in `.env`.
3. `docker compose up -d mcp`.
4. Ask the agent to list your resumes; you should see that account's resumes.

## Remove it from a client

```bash
claude mcp remove jobhunter --scope user
codex mcp remove jobhunter
```

## If it fails

| Symptom | Likely cause | Fix |
|---|---|---|
| "JOBHUNTER_USERNAME and JOBHUNTER_PASSWORD are not set" | `.env` has no MCP account, or the container predates it | Add both, then `docker compose up -d mcp` |
| "Login to http://gpt-jobhunter:8000 as '...' failed (401)" | Wrong password, or the database no longer holds that account (for example after `docker compose down -v`) | Sign in at <http://localhost:8501> with the same values; restore a backup ([runbook 06](06-database-backup-and-reset.md)) or register again |
| "Cannot reach the Job Hunter backend" | `gpt-jobhunter` is down or still starting | `docker compose ps`; `docker compose logs gpt-jobhunter` |
| Client shows the server as failed | `mcp` is not running, or another process holds 8765 | `docker compose ps mcp`; `lsof -iTCP:8765 -sTCP:LISTEN` |
| `mcp` stays in "Created" | It waits for `gpt-jobhunter` to report healthy | Fix the app first ([runbook 02](02-deploy-with-docker.md)) |
| `search_jobs` or `run_onboarding` times out in Codex | Codex's tool timeout is shorter than a search | `tool_timeout_sec = 600` under `[mcp_servers.jobhunter]` in `~/.codex/config.toml` |
| A tool error says "is not allowed: the Job Hunter MCP server never deletes or overwrites data" | The request was a delete, an overwrite or a hide; the server refuses those by design | Do it in the web UI |
| HTTP 421 "Invalid Host header" | The client used a host name other than `localhost`, `127.0.0.1` or `[::1]` | Use `http://127.0.0.1:8765/mcp` |
| `list_jobs` ranks for a different resume | Scores are one per job, shared, and rewritten by `score_jobs` and `run_onboarding` | Run `score_jobs` for the resume you want, then list |
| `add_resume` says the name already exists | The server never replaces a resume | Pick a new name, or edit the resume in the web UI |


## HTTP client authentication

Local use needs no changes. For a private shared token, set MCP_AUTH_TOKEN
on the service and send it as a bearer credential. Rotate both ends together.
For hosted OAuth, follow the [settings and token contract](../../mcp_server/README.md#optional-oauth-sign-in).
The operator maintains the identity provider, owner, client registrations and DNS.

1. Register each client separately with exact callbacks and S256 PKCE. Disable
   public signup for a single-owner deployment. Confirm the issuer can bind
   initial and refreshed access tokens to the HTTPS MCP URL.
2. Configure the MCP process, remove the shared token, then restart. Keep
   direct access to both service ports closed. Forward the resource metadata
   path and /mcp through HTTPS. Preserve Host, Authorization, Origin and
   MCP session headers. Allow streaming and disable caching of MCP requests.
3. From staging, request /mcp without credentials. Expect 401 with a
   WWW-Authenticate resource_metadata link. Fetch that link without a token
   and verify the resource, issuer and scope. Never print bearer credentials.
4. Connect each registered client, sign in as the owner, list tools and call
   get_stats. Refresh and repeat. Verify that another account, an ID token
   and a token for another audience fail. Keep ingress closed until these pass.

| Symptom | Check |
|---|---|
| Startup refused | Supply every OAuth setting and remove MCP_AUTH_TOKEN, or remove every OAuth setting for local use. |
| 401 | Verify issuer, keys, expiration, resource audience, owner and client ID. Check resource binding again after refresh. |
| 403 | Check scope and the browser origin allowlist. |
| 421 | Preserve Host and compare it with MCP_ALLOWED_HOSTS. |

To roll back, close ingress first. Restore the previous private settings,
restart the service and verify the private client can connect.
