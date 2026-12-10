## 1. MCP server

- [x] 1.1 `mcp_server/` package with its own `pyproject.toml`, `Dockerfile` and `jobhunter-mcp` entry point
- [x] 1.2 HTTP client: login from `JOBHUNTER_USERNAME` / `JOBHUNTER_PASSWORD`, one re-login on 401, readable errors
- [x] 1.3 14 tools, each one backend call; each description says whether it calls a paid API
- [x] 1.4 `list_jobs` capped at 50 per page, descriptions only on request; tracked jobs keep `job_id`
- [x] 1.5 Keyless tests through a real MCP client session against a fake backend (25)
- [x] 1.6 Route allowlist in the client: no `DELETE`, no `PUT /resumes/{name}`, no `/jobs/pass`, no `/initialize`; `add_resume` refuses an existing name; a test checks every tool's requests

## 2. Deployment

- [x] 2.1 A test that `DATABASE_PATH` (added in #199) moves the database
- [x] 2.2 `docker-compose.yml`: `mcp` service and ports on `127.0.0.1`, on top of the volume and `env_file` from #199
- [x] 2.3 Check: data survives `down` and `up --force-recreate`; an old Compose database migrates by the runbook steps

## 3. Remote filter

- [x] 3.1 Match "Remote" / "Not Remote" and "Yes" / "No" in the listing and the optimizer, with tests

## 4. Docs and CI

- [x] 4.1 `mcp_server/README.md`, runbook 08, ADR 0008, C4, runbooks 02, 03 and 06, README, INSTALLATION, QUICKSTART, CONTRIBUTING, CLAUDE.md
- [x] 4.2 `.github/workflows/mcp-server.yml`
- [x] 4.3 Claude Code and Codex each called a tool through the documented config
