<p align="center">
  <img src="docs/assets/banner.svg" alt="GPT Job Hunter: rank every job posting by how well it matches your resume" width="100%">
</p>

**Job seekers upload a resume and get every posting ranked from 0 to 100% by how closely it matches, plus an ATS score, a rewrite aimed at the best matches and a board to track applications.**

[![CI](https://github.com/espin086/GPT-Jobhunter/actions/workflows/python_application.yml/badge.svg)](https://github.com/espin086/GPT-Jobhunter/actions/workflows/python_application.yml)
[![Repo hygiene](https://github.com/espin086/GPT-Jobhunter/actions/workflows/repo-hygiene.yml/badge.svg)](https://github.com/espin086/GPT-Jobhunter/actions/workflows/repo-hygiene.yml)
[![Secret scan](https://github.com/espin086/GPT-Jobhunter/actions/workflows/secret-scan.yml/badge.svg)](https://github.com/espin086/GPT-Jobhunter/actions/workflows/secret-scan.yml)
[![License](https://img.shields.io/github/license/espin086/GPT-Jobhunter)](https://github.com/espin086/GPT-Jobhunter/blob/main/LICENSE.md)

## Why it matters

A job search means reading hundreds of postings to find the few that fit, and a resume that never mentions a posting's exact words can be filtered out by applicant tracking systems (ATS) before a person sees it. Keyword search misses a fit when the wording differs: "led a cross-functional engineering team" and "managed engineers across departments" share no keywords. GPT Job Hunter compares meaning instead of words, so the postings that fit rise to the top, and it shows which keywords your resume is missing for them.

## What you can do with it

| You want to | GPT Job Hunter gives you |
|---|---|
| Find the postings that fit you | Every posting scored 0 to 100% against your resume by meaning, not by shared keywords |
| Know what to search for | Job title suggestions generated from your resume |
| Narrow a long list | Filters for location, company, job title, job type, minimum salary, remote or on-site, and a minimum match score |
| Get past automated screening | An ATS score from 0 to 100, missing keywords, keyword swaps and formatting tips, based on your resume's own content |
| Apply with a resume that fits the role | A rewrite of your resume aimed at your top matches, downloadable as a Word file. Your experience stays the same; the wording changes |
| Keep applications organized | A board with five columns: Apply, HR Screen, 1st Round, 2nd Round and Rejected/Ghosted |
| Use more than one resume | Several stored resumes, one picked per search |
| Run it from an AI agent | An MCP server, so Claude Code, Claude Desktop or Codex can search, score, rewrite and track for you |

## See it in action

The full flow, from resume upload to ranked matches:

[![GPT Job Hunter demo](https://img.youtube.com/vi/4583HitSHdg/maxresdefault.jpg)](https://youtu.be/4583HitSHdg)

Screenshots are from the dark theme built on the [ui-ux-designs](https://github.com/espin086/ui-ux-designs-) tokens, with demo data.

Sign in:

![Login](images/jobhunter_login.png)

ATS score for a resume:

![ATS score](images/jobhunter_ats_score.png)

ATS tips:

![ATS optimization tips](images/jobhunter_ats_optimization_tips.png)

Ranked matches, with match score, salary and work style on each card:

![Job matches](images/jobhunter_jobmatches.png)

A rewritten resume aimed at the top matches:

![AI generated resume](images/jobhunter_ai_generated_resume.png)

The application board:

![Job tracker](images/jobhunter_jobtracker.png)

## Get started

You need an [OpenAI API key](https://platform.openai.com/api-keys) and a [RapidAPI key](https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch) (the free tier gives 1,000 searches a month).

```bash
git clone https://github.com/espin086/GPT-Jobhunter.git
cd GPT-Jobhunter
cp .env.example .env     # add OPENAI_API_KEY, RAPID_API_KEY and JWT_SECRET_KEY (openssl rand -hex 32)
make dev                 # backend on :8000, app on :8501
```

Open http://localhost:8501, create an account and upload a resume. [QUICKSTART.md](QUICKSTART.md) walks each step with a check after it. `make dev` starts from an empty database on every run; to keep your account and jobs between restarts, see [runbook 01](docs/runbooks/01-local-development.md).

### Preview US postings without a key

From the repository after `poetry install`, try a title search in the free
daily US feed from The [Jobs API](https://thejobsapi.com/).

```bash
poetry run python -m jobhunter.us_feed "engineer"
```

This prints up to ten employers, titles and original links. Only the title
and limit go to the feed. Add `--save` to import the current matches into
your configured SQLite database. The usual loader skips existing company
and title pairs and may use OpenAI credits for embeddings if configured.
The web search still uses JSearch.

### Use it from Claude or Codex (MCP)

GPT Job Hunter ships an [MCP](https://modelcontextprotocol.io) server, so an AI agent can drive it: "find ML engineer jobs in Los Angeles, rank them against my resume and track the top three". Docker Compose runs the app and the server together, with your jobs, resumes and accounts on a volume that survives rebuilds:

```bash
cp .env.example .env                       # keys, plus JOBHUNTER_USERNAME and JOBHUNTER_PASSWORD
docker compose up -d --build               # app on :8501, MCP server on :8765
```

Already running GPT Job Hunter with an older `docker-compose.yml`? Its database lives inside the container, so copy it out before you rebuild: [runbook 02, "Moving from an older Compose setup"](docs/runbooks/02-deploy-with-docker.md#moving-from-an-older-compose-setup).

Register that account at http://localhost:8501, then connect your agent:

```bash
claude mcp add --transport http --scope user jobhunter http://127.0.0.1:8765/mcp   # Claude Code
codex mcp add jobhunter --url http://127.0.0.1:8765/mcp                             # Codex
```

Agents can search, score, add resumes and move jobs on the tracker, but cannot delete anything or overwrite your resumes: the server refuses those requests before they reach the app.

[mcp_server/README.md](mcp_server/README.md) has the full guide: the 14 tools, Claude Desktop, running without Docker, the Codex timeout setting and a failure table.

## How it works

A search pulls postings from the JSearch API into SQLite. OpenAI embeddings are generated for your resume and for every posting description, and each posting is ranked by cosine similarity against the resume. A FastAPI backend owns the pipeline and the database; the Streamlit app is a client of its REST API, so the two can be tested and deployed separately.

```mermaid
flowchart LR
    R[Resume PDF or TXT] --> A[Streamlit app :8501]
    A <-->|REST| B[FastAPI backend :8000]
    B --> S[JSearch job search API]
    B --> E[OpenAI embeddings and GPT]
    B --> D[(SQLite)]
```

**Built with**
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-412991?logo=openai&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?logo=pandas&logoColor=white)
![Poetry](https://img.shields.io/badge/Poetry-60A5FA?logo=poetry&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?logo=githubactions&logoColor=white)

## Status and roadmap

**In use, maintained** (checked 2026-11-30). Issues and pull requests are read and answered; see [CONTRIBUTING.md](CONTRIBUTING.md) to propose a change.

Shipped: automatic resume analysis after onboarding, streamlined onboarding, ATS resume optimizer, resume rewriting, job title suggestions and the application board.

Planned, not built yet:

- Browser extension to apply from LinkedIn and Indeed
- Email alerts for new high-match jobs
- Cover letter generator
- Interview prep questions for each job
- Salary insights
- Team accounts for bootcamps and universities
- Mobile app

Known limitations:

- Searches US-based listings by default; the search form also offers the UK, Canada, Australia and Germany
- Needs paid OpenAI API access for matching
- Works best on tech and professional roles
- Job freshness depends on the RapidAPI provider
- Built for one person on one machine. Match scores and dismissed jobs are shared across accounts, and several API routes need no login. Read the [known gaps](docs/architecture/c4.md#known-gaps) before putting it on a shared or public host

## For developers

### Layout

| Path | What is there |
|---|---|
| `jobhunter/backend/` | FastAPI app: `api.py` (routes), `services.py` (embeddings, ATS analysis, resume generation), `auth_service.py`, `models.py` |
| `jobhunter/frontend/streamlit_app.py` | Streamlit app |
| `jobhunter/frontend/theme.py` | Design tokens and CSS for the UI; colors, spacing and radius come only from here |
| `.streamlit/config.toml` | Streamlit widget theme; keep it in step with `theme.py` |
| `jobhunter/` | ETL and helpers: `extract.py`, `dataTransformer.py`, `load.py`, `SQLiteHandler.py`, `textAnalysis.py`, `text_similarity.py`, `cli.py` |
| `mcp_server/` | MCP server for AI agents: its own package, image and tests; calls the backend over HTTP |
| `tests/` | pytest suite |
| `docs/` | Architecture, decision records and runbooks |
| `openapi.json` | API contract |

### API keys

- **OpenAI API key.** Used for resume similarity scoring, job title suggestions and ATS analysis. Earlier docs estimated about $0.02 per 1,000 jobs analyzed. [Get one](https://platform.openai.com/api-keys).
- **RapidAPI key.** Used to fetch job listings through the JSearch API. Free tier: 1,000 searches a month. [Get one](https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch).
- **JWT secret.** `JWT_SECRET_KEY` signs login tokens. Generate with `openssl rand -hex 32`. See [runbook 03](docs/runbooks/03-api-keys-and-secrets.md).

### Install options

Step by step with a check at each stage: [QUICKSTART.md](QUICKSTART.md). Every install option: [INSTALLATION.md](INSTALLATION.md). Python 3.11 or 3.12, with Poetry for dependencies and Docker optional.

```bash
make dev        # run locally, auto-reload, resets the database on every start
make prod       # build and run with Docker
docker compose up -d --build   # Docker with the database on a volume, plus the MCP server
make stop       # stop local and Docker services
make help       # every target
```

### Tests

```bash
poetry run pytest tests/ --ignore=tests/search_jobs_test.py --ignore=tests/test_embedding.py   # no API keys needed
make test       # everything; calls live APIs, so it needs RAPID_API_KEY and OPENAI_API_KEY (use keys with a spend limit)
make coverage   # with a coverage report
mcp_server/.venv/bin/python -m pytest mcp_server/tests -q   # MCP server; setup in mcp_server/README.md
```

### API reference

Interactive docs at http://localhost:8000/docs while the backend runs. The same contract is in `openapi.json`; regenerate it with `make openapi`. Route groups: `/auth` (register, login, logout, password reset), `/jobs` (search, list, save, pass, tracked jobs and status), `/resumes` (upload, edit, suggest titles, optimize, generate, download Word), `/similarity/update`, `/onboarding/process`, `/health`, `/stats`.

### Documentation

| Read this | For |
|---|---|
| [QUICKSTART.md](QUICKSTART.md) | From a fresh clone to ranked jobs in about 15 minutes |
| [INSTALLATION.md](INSTALLATION.md) | Every install option, in detail |
| [mcp_server/README.md](mcp_server/README.md) | Connect Claude Code, Claude Desktop or Codex through the MCP server |
| [docs/architecture/c4.md](docs/architecture/c4.md) | C4 diagrams: context, containers, components, deployment, data model, run sequences, and the known gaps |
| [docs/decisions/](docs/decisions/README.md) | Architecture decision records: why embeddings, why two services, why SQLite, why JSearch, how accounts work, why one container, why the MCP server calls the API |
| [docs/runbooks/](docs/README.md#runbooks) | Step by step: local development, Docker, keys, search and rate limits, match scores, database backup, accounts, the MCP server |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to propose and submit a change |
| [CLAUDE.md](CLAUDE.md) | Short guide for coding agents working in this repository |

### Contributing

1. Find or open the issue your change closes.
2. Fork, then branch from `main` with the issue number in the name (`fix/165-rate-limit-backoff`).
3. Make the change with a test.
4. Run the tests that need no API keys (command above).
5. Open a pull request whose body contains `Closes #<issue number>`.

The full guide, including which docs to update with which change, is [CONTRIBUTING.md](CONTRIBUTING.md).

### Support

- [GitHub Issues](https://github.com/espin086/GPT-Jobhunter/issues)
- [GitHub Discussions](https://github.com/espin086/GPT-Jobhunter/discussions)
- Something broken? Start with the "If it fails" table in the matching [runbook](docs/README.md#runbooks).

## License

MIT. See [LICENSE.md](LICENSE.md).

If this project helped your search, a star on the repo is appreciated.
