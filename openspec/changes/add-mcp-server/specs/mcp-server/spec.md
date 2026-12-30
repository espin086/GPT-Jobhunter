## ADDED Requirements

### Requirement: MCP tools wrap the backend

The system SHALL provide an MCP server whose every tool makes calls only to existing backend routes and holds no job logic of its own. It SHALL offer `get_stats`, `search_jobs`, `list_jobs`, `count_jobs`, `list_resumes`, `get_resume`, `add_resume`, `suggest_job_titles`, `score_jobs`, `optimize_resume`, `save_job`, `list_tracked_jobs`, `move_job` and `run_onboarding`, and no tool that deletes a resume, a posting or the database.

#### Scenario: Tools listed

- **WHEN** an MCP client lists the server's tools
- **THEN** it receives exactly those 14 tools

#### Scenario: Cost stated

- **WHEN** an MCP client reads a tool's description
- **THEN** the description says either that the tool calls JSearch or OpenAI (paid) or that it makes no outside calls

### Requirement: Agents cannot delete or overwrite

The MCP server SHALL send only requests on a fixed allowlist of backend routes and SHALL refuse any other method and path before sending it, including every `DELETE`, `PUT /resumes/{name}`, `POST /jobs/pass` and `POST /initialize`. `add_resume` SHALL refuse a resume name that already exists for the account.

#### Scenario: Delete refused

- **WHEN** any code in the server asks the client for `DELETE /resumes/old.txt`
- **THEN** the client raises an error saying the server never deletes or overwrites data, and no request reaches the backend

#### Scenario: Existing resume kept

- **WHEN** an agent calls `add_resume` with a name the account already has
- **THEN** the tool returns an error and the stored resume is unchanged

#### Scenario: Every tool stays on the allowlist

- **WHEN** each tool is called once against a fake backend
- **THEN** every request it sent matches the allowlist

### Requirement: Loopback names by default

Unless explicitly extended with authenticated host and origin allowlists, over streamable HTTP the MCP server SHALL reject a request whose `Host` header is not `localhost`, `127.0.0.1` or `[::1]` (any port), or whose `Origin` header is set to anything else, including when it listens on `0.0.0.0` in a container.

#### Scenario: Foreign host

- **WHEN** a request arrives with `Host: evil.example:8765`
- **THEN** it is refused before any tool runs

### Requirement: One account per server

The MCP server SHALL sign in to the backend with `JOBHUNTER_USERNAME` and `JOBHUNTER_PASSWORD`, send the token on every account-scoped call, and sign in once more when the backend answers 401.

#### Scenario: Expired token

- **WHEN** the backend answers 401 to an account-scoped call
- **THEN** the server signs in again and repeats the call once

#### Scenario: No account configured

- **WHEN** an account-scoped tool is called and either setting is missing
- **THEN** the tool returns an error that names both settings

### Requirement: Results sized for an agent

`list_jobs` SHALL rank by each job's current shared score (rewritten by `score_jobs` and `run_onboarding`), SHALL NOT offer a per-resume filter the backend ignores, and SHALL return at most 50 postings per call, each as a summary without the description unless `include_description` is set, in which case the description is cut to 1,500 characters.

#### Scenario: Oversized page

- **WHEN** an agent calls `list_jobs` with `limit` 5000
- **THEN** the server asks the backend for 50

### Requirement: Tracked jobs can be moved by their listed id

`list_tracked_jobs` SHALL return each entry's `job_id`, and `move_job` SHALL accept that id and one of apply, hr_screen, round_1, round_2 or rejected.

#### Scenario: Move a tracked job

- **WHEN** an agent lists tracked jobs and calls `move_job` with an entry's `job_id` and "hr_screen"
- **THEN** that posting moves to hr_screen

### Requirement: Backend errors reach the agent

The MCP server SHALL return a tool error containing the backend's status code and detail when a call fails, and the backend URL when it cannot be reached.

#### Scenario: Unknown resume

- **WHEN** an agent reads a resume that does not exist
- **THEN** the tool error contains 404 and the backend's "not found" message
