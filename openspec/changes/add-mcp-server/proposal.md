## Why

AI agents (Claude Code, Claude Desktop, Codex) cannot use GPT Job Hunter: the only interfaces are the Streamlit UI and a REST API that needs a login token. An MCP server gives agents typed tools to search, score, improve a resume and move jobs on the tracker. It also needs a Docker deployment that keeps data, because the current `docker-compose.yml` mounts paths the app never writes to, so every rebuild loses the database.

This is the first slice of #183 (An AI agent has no way to drive GPT Job Hunter (no MCP server)). That issue's CLI-based design depends on #181 and #182, which are not built; this slice wraps the REST API instead (ADR 0008).

## What Changes

- New package `mcp_server/` (`jobhunter-mcp`): an MCP server with 14 tools, each one call to an existing backend route, signed in as one account. Streamable HTTP and stdio. Agents cannot delete or overwrite: the client sends only allowlisted routes, and `add_resume` refuses an existing name.
- `docker-compose.yml`: a second service `mcp` on `127.0.0.1:8765`; the `jobhunter-db` volume and `DATABASE_PATH` from #199 are kept; `JWT_SECRET_KEY` passed through; every port bound to `127.0.0.1`.
- Remote filter fix: `is_remote` now matches the values the importer stores ("Remote" / "Not Remote") as well as the legacy "Yes" / "No", in the listing and in the resume optimizer.
- CI workflow `mcp-server.yml`; docs for Claude Code, Claude Desktop and Codex.

## Impact

- Affected specs: new `mcp-server`; modified `job-matching` (Filters), `platform-operations` (Docker Compose deployment).
- Affected code: `mcp_server/**`, `jobhunter/backend/services.py`, `docker-compose.yml`, `.env.example`, `.github/workflows/mcp-server.yml`.
- No change to the app's dependencies. Existing Compose users must copy their database out before rebuilding (runbook 02).

## Deferred from #183

`get_job` (needs a single-posting route), `doctor` (#182), `rewrite_resume`, the request count from `search_jobs`, CLI-matching error categories (#181), and the `pip install "<name>[mcp]"` extra with `jobhunter mcp` (blocked by the FastAPI `anyio<4` pin, ADR 0008).
