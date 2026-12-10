## ADDED Requirements

### Requirement: Docker Compose deployment keeps its data

The system SHALL provide a Docker Compose deployment that keeps the database on a named volume (through `DATABASE_PATH`), runs the MCP server as a second service, reads `JWT_SECRET_KEY` from the `.env` file without overriding it, and binds every published port to `127.0.0.1`.

#### Scenario: Containers replaced

- **WHEN** the stack is stopped with `docker compose down` and started again with recreated containers
- **THEN** accounts, resumes, postings and tracked jobs are unchanged

#### Scenario: Database path setting

- **WHEN** `DATABASE_PATH` is set
- **THEN** the backend reads and writes the database at that path

## MODIFIED Requirements

### Requirement: One SQLite file at a fixed path

The system SHALL keep all durable data in one SQLite file, `all_jobs.db`. By default it lives inside the
`jobhunter` package directory; when `DATABASE_PATH` is set, the backend uses that path instead.

#### Scenario: File removed

- **WHEN** the file is deleted and the backend restarts
- **THEN** the system starts empty, with no accounts, resumes or postings
