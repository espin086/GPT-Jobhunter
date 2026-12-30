## Job Hunter for AI assistants

Connect an MCP client to search jobs, score matches against a resume and track applications.
The server offers 14 tools and uses your existing Job Hunter account.

- Run locally over stdio or loopback HTTP without setting up an OAuth provider.
- Use a private bearer token or opt into hosted OAuth for one owner and multiple registered clients.
- Disable open registration and restrict browser origins on hosted deployments.

## Other changes since v.0.6.0

- Job search now uses JSearch v2. The resume optimizer shows how many jobs match the selected filters.
- The web interface has a refreshed theme.
- Docker Compose keeps SQLite on a named volume. App and MCP images support Linux on ARM64 and AMD64.

## Before upgrading

Back up SQLite before replacing containers. Confirm the new volume contains your existing
data before resuming searches. Hosted OAuth requires your own authorization server and
HTTPS endpoint. Local users can keep their current authentication settings.

See the [Docker upgrade guide](https://github.com/espin086/GPT-Jobhunter/blob/v.0.7.0/docs/runbooks/02-deploy-with-docker.md)
and [MCP setup guide](https://github.com/espin086/GPT-Jobhunter/blob/v.0.7.0/mcp_server/README.md).
