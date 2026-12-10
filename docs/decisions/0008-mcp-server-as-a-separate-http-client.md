# 0008. An MCP server that calls the REST API from its own package and container

**Status:** accepted · **In the code since:** 2026-12-10 · **Recorded:** 2026-12-10

## Context

AI agents (Claude Code, Claude Desktop, Codex) had no way to use GPT Job Hunter: every
feature sat behind the Streamlit UI or raw REST calls with a JWT ([#183: An AI agent has no way to drive GPT Job Hunter (no MCP server)](https://github.com/espin086/GPT-Jobhunter/issues/183)).
The Model Context Protocol (MCP) is how these agents discover and call outside tools. The
project rules say a new surface wraps the backend services and does not copy them, and that
user data stays scoped to its owner ([openspec/project.md](../../openspec/project.md)).

The official MCP Python SDK (`mcp` 1.x) needs `anyio>=4.5`, `uvicorn>=0.31.1` and
`python-multipart>=0.0.9`. The app pins FastAPI 0.104, which requires `anyio<4`, so the SDK
cannot be installed into the app's environment without upgrading FastAPI.

## Decision

1. The MCP server lives in `mcp_server/` as its own package (`jobhunter-mcp`), with its own
   `pyproject.toml`, `Dockerfile` and tests. It does not import the `jobhunter` package.
2. Every tool is one HTTP call to an existing backend endpoint. The server signs in once
   with `JOBHUNTER_USERNAME` and `JOBHUNTER_PASSWORD`, keeps the JWT, and signs in again on
   a 401. The backend's per-user scoping applies to the agent as it does to the UI.
3. It serves streamable HTTP on port 8765 in Docker Compose (service `mcp`) and stdio when
   a client starts it directly.
4. Compose publishes every port on `127.0.0.1` only, and keeps the database on a named
   volume through `DATABASE_PATH` ([ADR 0007](0007-jsearch-search-v2-and-a-database-volume.md)).
5. `list_jobs` returns a short summary of each job and leaves out descriptions unless asked,
   so one call does not fill an agent's context with postings.

## Options considered

| Option | Why not |
|---|---|
| Mount MCP on the FastAPI app (`app.mount("/mcp", ...)`) | One process, no login needed, but it needs the FastAPI upgrade first, and tools would call services directly, bypassing the routes' auth |
| Import `jobhunter.backend.services` in the MCP server | No HTTP hop, but the dependency clash above, and user scoping would be re-implemented outside the routes |
| Upgrade FastAPI, then either of the above | Worth doing on its own merits, but it touches every route and the frontend; too much risk to bundle with a new feature |
| Generate tools from `openapi.json` | No hand-written tools, but 28 raw endpoints with auth and pagination details make a poor agent interface |

## Consequences

- **No change to the app's dependencies,** and the MCP image is small: 270 MB against
  1.75 GB for the app image, with 56 MB of Python packages and no app code.
- **One extra network hop** per tool call, inside the Compose network. Negligible next to the
  JSearch and OpenAI calls the slow tools make.
- **One account per server.** Several people need several MCP servers, each with its own
  login. Fine for a tool built for one person on one machine.
- **The MCP endpoint has no authentication of its own;** whoever reaches port 8765 acts as
  the configured account. It is bound to `127.0.0.1`.
- **Agents cannot delete or overwrite.** The client sends only routes on its allowlist
  (`ALLOWED_ROUTES` in `client.py`) and refuses every `DELETE`, `PUT /resumes/{name}`,
  `POST /jobs/pass` and `POST /initialize` before they leave the process. Hiding a job is
  left out because it hides it for every account with no undo. Those actions stay in the web UI.
- **A new backend feature needs a tool added by hand** in `mcp_server/jobhunter_mcp/server.py`, and its route on the allowlist.
- **Builds on the Compose volume from [ADR 0007](0007-jsearch-search-v2-and-a-database-volume.md).** The `mcp`
  service adds no storage of its own; `make prod` still has no volume.

## Revisit when

FastAPI is upgraded past the `anyio<4` pin (then mounting MCP on the app becomes the simpler
option), the app is hosted for more than one person, or MCP clients need OAuth sign-in.

## Review

A second model (Codex) challenged this record before it was accepted. Fixed as a result:
tracked jobs now keep their `job_id`, so `move_job` works on what `list_tracked_jobs` returns;
the remote filter now matches the values the importer stores; `list_jobs` is capped at 50 per
page; tool names follow #183 (An AI agent has no way to drive GPT Job Hunter (no MCP server));
every tool says whether it calls a paid API; the README warns existing Compose users before
the rebuild; the migration from an old Compose database was run end to end; and a CI
workflow runs the MCP tests and builds the image.

Not taken: the `pip install "<name>[mcp]"` extra with `jobhunter mcp` that #183 asks for. It
needs the FastAPI upgrade above, and the CLI from #181 (There is no command-line interface
to the backend operations). Also deferred: `get_job` (no single-posting route), `doctor`
(#182, A new install has no init command to set itself up and no doctor command to say what
is wrong), `rewrite_resume`, and a JSearch request count from `search_jobs` (the backend does
not report one). They stay open on #183.

A second Codex review on 2026-12-10, after the rebase onto #199 and the no-delete change,
led to these fixes: HTTP requests must carry a loopback `Host` and `Origin` (DNS-rebinding
protection, which the SDK turns off on `0.0.0.0`); `list_jobs` lost its `resume_name`
argument, which the backend ignored; Compose no longer sends an empty `JWT_SECRET_KEY` that
overrode `env_file`; the database settings follow #199 (`DATABASE_PATH`, `jobhunter-db`).

Not taken here: a create-only resume route that returns 409. `add_resume` checks the name
and then uploads, so two clients racing on the same new name could still replace one; that
needs a backend change. Caller authentication on port 8765 stays a known gap: it is bound to
`127.0.0.1` and now rejects foreign `Host` and `Origin`. Rejecting a missing or placeholder
`JWT_SECRET_KEY` at startup is backend work that predates this change.

A Codex review of the whole branch diff the same day led to more fixes: resume names are
URL-encoded in the path (`C# Resume.txt` used to read `/resumes/C`); a backend answer of
`success: false` (an unknown job, a job not on your tracker) is now a tool error, not a
success; bare `localhost` without a port passes the `Host` check; the SDK floor is
`mcp>=1.30`, the version tested. Not taken: rejecting unknown tool arguments (the SDK drops
them and every tool is one fixed call), a trust check on posting text before an agent acts
on it (the agent client's job), and moving the account password out of the environment
(normal for a local Compose service; the docs keep it in the git-ignored `.env`).

