# GPT Job Hunter MCP server

Use GPT Job Hunter from an AI agent instead of the web UI. With this server connected, you
can ask Claude Code, Claude Desktop or Codex to "find ML engineer jobs in Los Angeles, rank
them against my resume and track the top three", and the agent does it with Job Hunter's
own search, scoring and tracker.

The server speaks the [Model Context Protocol](https://modelcontextprotocol.io) (MCP). It
holds no job logic of its own: every tool is one call to the Job Hunter backend, made as
one Job Hunter user. Your resumes and tracked jobs stay scoped to that user, exactly as in
the web UI.

```mermaid
flowchart LR
    agent["Claude Code / Claude Desktop / Codex"] -- "MCP (HTTP or stdio)" --> mcp["jobhunter-mcp<br/>port 8765"]
    mcp -- "REST + JWT login" --> api["Job Hunter backend<br/>port 8000"]
    api --> db[("SQLite on the<br/>jobhunter-db volume")]
    api --> ext["JSearch, OpenAI"]
```

## Tools

| Tool | What it does | Calls paid APIs |
|---|---|---|
| `get_stats` | Backend health, plus job and resume counts | No |
| `add_resume` | Saves a new resume as plain text; refuses a name that already exists | No |
| `list_resumes`, `get_resume` | Lists your resumes, reads one | No |
| `suggest_job_titles` | Job titles that fit a resume | OpenAI |
| `search_jobs` | Fetches new postings for a list of titles and stores them | JSearch, OpenAI |
| `score_jobs` | Scores every stored job against a resume (0 to 1) | OpenAI |
| `list_jobs` | Stored jobs, ranked by the current shared scores (rewritten by `score_jobs` and `run_onboarding`), with filters; at most 50 per page, descriptions on request | No |
| `count_jobs` | How many stored jobs match the filters | No |
| `optimize_resume` | Missing keywords, suggested edits and ATS tips from your best matches | OpenAI |
| `save_job`, `list_tracked_jobs`, `move_job` | Your application tracker (apply, hr_screen, round_1, round_2, rejected) | No |
| `run_onboarding` | Titles, search, scoring and resume analysis in one call | JSearch, OpenAI |

### Agents cannot delete or overwrite

No tool deletes anything or overwrites what you entered (resumes, tracked jobs). The client in
`jobhunter_mcp/client.py` only sends requests that match `ALLOWED_ROUTES`, and refuses
everything else before it leaves the process: every `DELETE`, replacing a resume
(`PUT /resumes/{name}`), hiding a job for every user (`POST /jobs/pass`), and
`POST /initialize`. `add_resume` checks the name first and will not replace a resume
that exists. Deleting, renaming and hiding stay in the web UI. Computed data is refreshed:
`search_jobs` updates fetched postings, `score_jobs` and `run_onboarding` rewrite the match
scores (one per job, shared by every account). `optimize_resume` only returns its analysis. A test calls every tool
and checks each request against the list.

By default HTTP clients must use `localhost`, `127.0.0.1` or `[::1]`. The server rejects
unexpected hosts with 421 and unexpected origins with 403. For remote clients, see
[HTTP client authentication](#http-client-authentication).

`search_jobs` and `run_onboarding` can take several minutes. See
[Codex](#codex) for the timeout setting they need there.

## 1. Run it

### With Docker (recommended)

The repository's `docker-compose.yml` runs the app and this server together, with the
database on a named volume (`jobhunter-db`), so jobs, resumes, accounts and tracked jobs
survive restarts, rebuilds and upgrades.

0. **Already running an older Compose setup?** Its database is inside the container, not on
   the volume. Copy it out first ([runbook 02, "Moving from an older Compose setup"](../docs/runbooks/02-deploy-with-docker.md#moving-from-an-older-compose-setup)),
   or the rebuild below starts from an empty database.
1. Set up `.env` in the repository root from `.env.example`
   ([runbook 03](../docs/runbooks/03-api-keys-and-secrets.md)): `OPENAI_API_KEY`,
   `RAPID_API_KEY` and `JWT_SECRET_KEY`.
2. Start the app and create your account:

   ```bash
   docker compose up -d --build gpt-jobhunter
   ```

   Open <http://localhost:8501> and register. The MCP server signs in as this account.
3. Add the account to `.env`:

   ```
   JOBHUNTER_USERNAME=<your username or email>
   JOBHUNTER_PASSWORD=<your password>
   ```

4. Start everything:

   ```bash
   docker compose up -d --build
   ```

The MCP endpoint is `http://127.0.0.1:8765/mcp`. All ports are bound to `127.0.0.1`, so
only your machine can reach them.

### Without Docker

Run the backend as usual (`make dev`, [runbook 01](../docs/runbooks/01-local-development.md)),
then install the server into its own virtual environment. It needs Python 3.10 or newer and
does not share the app's dependencies.

```bash
python3 -m venv mcp_server/.venv
mcp_server/.venv/bin/python -m pip install ./mcp_server
```

The agent will start `mcp_server/.venv/bin/jobhunter-mcp` itself (stdio). Use the absolute
path in the commands below; `pwd` in the repository root gives you the first part.

To serve it over HTTP instead:

```bash
JOBHUNTER_API_URL=http://127.0.0.1:8000 JOBHUNTER_USERNAME=<you> JOBHUNTER_PASSWORD=<password> \
  mcp_server/.venv/bin/jobhunter-mcp --transport streamable-http --port 8765
```

### Settings

| Variable | Default | Meaning |
|---|---|---|
| `JOBHUNTER_API_URL` | `http://localhost:8000` | Where the backend listens. Docker Compose sets `http://gpt-jobhunter:8000` |
| `JOBHUNTER_USERNAME` | none | Job Hunter account the agent acts as (username or email) |
| `JOBHUNTER_PASSWORD` | none | That account's password |
| `JOBHUNTER_TIMEOUT` | `600` | Seconds to wait for one backend call |

## 2. Connect Claude

### Claude Code

Docker (HTTP):

```bash
claude mcp add --transport http --scope user jobhunter http://127.0.0.1:8765/mcp
```

Without Docker (stdio):

```bash
claude mcp add --scope user jobhunter \
  -e JOBHUNTER_API_URL=http://127.0.0.1:8000 \
  -e JOBHUNTER_USERNAME=<you> -e JOBHUNTER_PASSWORD=<password> \
  -- /absolute/path/to/GPT-Jobhunter/mcp_server/.venv/bin/jobhunter-mcp
```

`--scope user` makes the server available in every project. Use `--scope project` to write
it to this repository's `.mcp.json` instead (do not do that with the stdio form, which
holds your password). Check it with `claude mcp list`, or `/mcp` inside a session, then
ask: "Use jobhunter to list my resumes."

### Claude Desktop

Add this to `claude_desktop_config.json` (Settings, Developer, Edit Config) and restart
Claude Desktop:

```json
{
  "mcpServers": {
    "jobhunter": {
      "command": "/absolute/path/to/GPT-Jobhunter/mcp_server/.venv/bin/jobhunter-mcp",
      "env": {
        "JOBHUNTER_API_URL": "http://127.0.0.1:8000",
        "JOBHUNTER_USERNAME": "<you>",
        "JOBHUNTER_PASSWORD": "<password>"
      }
    }
  }
}
```

This uses the stdio form, so it needs the local install above even when the backend runs in
Docker. This setup was not tested end to end; the Claude Code and Codex commands were.

## 3. Connect Codex

Docker (HTTP):

```bash
codex mcp add jobhunter --url http://127.0.0.1:8765/mcp
```

Without Docker (stdio):

```bash
codex mcp add jobhunter \
  --env JOBHUNTER_API_URL=http://127.0.0.1:8000 \
  --env JOBHUNTER_USERNAME=<you> --env JOBHUNTER_PASSWORD=<password> \
  -- /absolute/path/to/GPT-Jobhunter/mcp_server/.venv/bin/jobhunter-mcp
```

Then give the slow tools time to finish. Open `~/.codex/config.toml` and add one line under
the server's table:

```toml
[mcp_servers.jobhunter]
url = "http://127.0.0.1:8765/mcp"
tool_timeout_sec = 600
```

Check it with `codex mcp get jobhunter`, then ask: "Use jobhunter to list my resumes."

## Check it

```bash
curl -s http://127.0.0.1:8000/health          # backend: "status":"healthy"
docker compose ps                              # both services "Up"; gpt-jobhunter "healthy"
docker compose logs mcp | tail                 # "Uvicorn running on http://0.0.0.0:8765"
```

In the agent, `get_stats` should return the backend's health and counts, and
`list_resumes` should return your resumes.

## When it fails

| Symptom | Cause | Fix |
|---|---|---|
| "JOBHUNTER_USERNAME and JOBHUNTER_PASSWORD are not set" | The server has no account | Add both to `.env` (Docker) or the client's env settings, then `docker compose up -d` |
| "Login to ... failed (401)" | Wrong username or password, or the account does not exist in this database | Sign in at <http://localhost:8501> with the same values; register if needed |
| "Cannot reach the Job Hunter backend at http://gpt-jobhunter:8000" | The app container is down or still starting | `docker compose ps`, `docker compose logs gpt-jobhunter` |
| Agent shows the server as failed or disconnected | MCP container not running, or port 8765 taken | `docker compose ps mcp`; `lsof -iTCP:8765 -sTCP:LISTEN` |
| `search_jobs` times out in Codex | Codex's default tool timeout is shorter than a search | Set `tool_timeout_sec = 600` (above) |
| `search_jobs` fails with "RAPID_API_KEY is missing" | Key not set for the app container | [Runbook 03](../docs/runbooks/03-api-keys-and-secrets.md), then `docker compose up -d` |
| Every score is 0 | No OpenAI key, or scores not computed | Run `score_jobs`; [runbook 05](../docs/runbooks/05-embeddings-and-scores.md) |

## Develop

```bash
python3 -m venv mcp_server/.venv
mcp_server/.venv/bin/python -m pip install -e "./mcp_server[test]"
mcp_server/.venv/bin/python -m pytest mcp_server/tests -q
```

The tests run each tool through a real MCP client session against a fake backend, so they
need no API keys and no running app. A new tool wraps one backend endpoint; put job logic in
the backend, not here.

## HTTP client authentication

OAuth is optional. No cloud account or client registration is needed to use
stdio or the default local Compose setup. The MCP server still uses its own
Job Hunter credentials to call the backend. All authorized clients act as
that same user.

| Use case | Configuration |
|---|---|
| Local stdio | No HTTP settings. Only launch the process for trusted callers. |
| Local HTTP | Keep the default loopback binding and leave authentication settings unset. |
| Private client with a shared token | Set MCP_AUTH_TOKEN to a separate random value, for example from `openssl rand -hex 32`. Send it as a Bearer token on every request. |
| Hosted sign-in | Unset MCP_AUTH_TOKEN and configure all six OAuth settings below. |

Use TLS for remote access. Set `MCP_ALLOWED_HOSTS` to the exact host names
(including nonstandard ports) and `MCP_ALLOWED_ORIGINS` to any permitted browser
origins. Separate entries with commas. Extending either list requires authentication.
Keep the listener behind a trusted proxy. Host checks alone cannot protect a public port.

### Optional OAuth sign-in

The operator supplies an external authorization server and registers each client
with its exact redirect URI. Use authorization code with S256 PKCE. Configure
the following environment variables on the MCP process only. Compose users
who opt in must explicitly pass them to the MCP service.

| Variable | Example |
|---|---|
| MCP_ALLOWED_HOSTS | tools.example.org |
| MCP_OAUTH_RESOURCE_URL | https://tools.example.org/mcp |
| MCP_OAUTH_ISSUER | https://identity.example.org/pool |
| MCP_OAUTH_JWKS_URL | https://identity.example.org/pool/keys |
| MCP_OAUTH_OWNER_SUB | the owner's stable subject identifier at that issuer |
| MCP_OAUTH_CLIENT_IDS | desktop-client,editor-client |
| MCP_OAUTH_SCOPE | jobs/use |

Use the exact canonical issuer string from the provider. For an issuer without a
path the SDK requires a trailing slash. If the provider omits it, this configuration
is unsupported. Never change the issuer string to force a match.

The issuer must issue RS256 access tokens with a signing key ID, `iss`, `exp`,
`sub`, `client_id`, a space-separated `scope` and an `aud` containing the exact
resource URL. Require `token_use=access` or, when that claim is absent, the
RFC 9068 `at+jwt` token type. ID tokens and unbound tokens are refused.
Request the same resource on refresh. The MCP server validates every request
and never receives a provider client secret or refresh token.

Clients discover the issuer through the challenge on `/mcp` and public metadata at
`/.well-known/oauth-protected-resource/mcp`. See [runbook 08](../docs/runbooks/08-mcp-server.md)
for proxy requirements and checks.
