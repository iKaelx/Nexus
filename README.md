# 🔎 NEXUS SEARCH

**From a question to a source-cited report.** NEXUS SEARCH is a research platform built as Django microservices, with JWT authentication, background research jobs and a command-line client.

## Features

- 🧭 Three research depths: `quick`, `standard` and `deep`
- 🔄 Background jobs running a LangGraph workflow on a Celery worker
- 🌐 Live web sources through Tavily, or a mock search mode
- 📑 Reports built from cited source excerpts
- 🔐 JWT authentication and user-isolated research history
- 💻 CLI to submit and follow research jobs
- 🖥️ Web app (Django templates) that shares accounts and history with the CLI

## Services

| Service | Port | Role |
|---|---|---|
| `api_gateway` | 8000 | Web app, public REST entry point and JWT authentication |
| `research_service` | 8001 | Research jobs and history |
| `search_service` | 8002 | Normalized search provider interface |
| `report_service` | 8003 | Report preview |

## Quick start with Docker

```bash
cp .env.example .env
docker compose up --build
```

To run in the background, use `docker compose up --build -d`. Stop the services with `docker compose down`.

## Local setup without Docker

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-common.txt

.venv/bin/python services/api_gateway/manage.py migrate
.venv/bin/python services/research_service/manage.py migrate
.venv/bin/python services/search_service/manage.py migrate
.venv/bin/python services/report_service/manage.py migrate
```

Start each service in a separate terminal:

```bash
.venv/bin/python services/api_gateway/manage.py runserver 8000
.venv/bin/python services/research_service/manage.py runserver 8001
.venv/bin/python services/search_service/manage.py runserver 8002
.venv/bin/python services/report_service/manage.py runserver 8003
```

Research jobs also need Redis running and a Celery worker:

```bash
cd services/research_service
../../.venv/bin/celery -A config.celery:app worker -l INFO
```

## Web app

Once the services are running, open <http://localhost:8000/> in your browser. The web app has three screens:

- **New research**: type a question, choose Quick, Standard or Deep, and start.
- **Library**: every question you've researched, with filters (in progress, ready, failed or cancelled) and search.
- **Research page**: three tabs. **Progress** follows the five steps (plan, search, read, check, write) live, and lets you cancel. **Report** shows the report with a table of contents; each citation such as `S1` links to its source. **Sources** lists every cited page.

| New research | Library |
|---|---|
| ![New research](docs/screenshots/new.png) | ![Library](docs/screenshots/library.png) |
| **Progress** | **Report** |
| ![Research progress](docs/screenshots/detail-progress.png) | ![Report](docs/screenshots/detail-report.png) |
| **Sources** | **Dark mode** |
| ![Sources](docs/screenshots/detail-sources.png) | ![Library in dark mode](docs/screenshots/library-dark.png) |

The screenshots show sample data.

The web app and the CLI share the same accounts and the same research history. A job started in one appears in the other.
From the terminal, `nexus open` opens the web app, and `nexus open JOB_ID` opens one job.

The web app is built with Django templates inside the `api_gateway` service (the `web` app). Browsers sign in with a Django session. For each request, the gateway creates a JWT for the signed-in user and calls the Research Service the same way the CLI does.

## Command-line client

From the project root:

```bash
.venv/bin/pip install -e ./cli
source .venv/bin/activate
nexus health
nexus register
```

Submit and follow a job:

```bash
nexus research "Your research question" --depth standard
nexus list
nexus progress JOB_ID
nexus result JOB_ID
nexus open JOB_ID   # view the same job in the web app
```

The CLI stores its API token in `~/.config/nexus-search/config.json`. Expired access tokens are refreshed automatically when possible.

## Search providers

| Setting | Behavior |
|---|---|
| `SEARCH_PROVIDER=mock` | Jobs complete with an explicit no-sources report |
| `SEARCH_PROVIDER=tavily` | Live web sources (requires `TAVILY_API_KEY` in `.env`) |

## Main API

| Method | Endpoint |
|---|---|
| `POST` | `/api/auth/register/` |
| `POST` | `/api/auth/login/` |
| `GET` | `/api/auth/me/` |
| `POST` | `/api/research/` |
| `GET` | `/api/research/` |
| `GET` | `/api/research/{id}/` |
| `POST` | `/api/research/{id}/cancel/` |
| `GET` | `/api/research/{id}/progress/` |
| `GET` | `/api/research/{id}/report/` |
| `GET` | `/api/health/` |

## Current limitations

- LLM-based synthesis and independent factual verification are not yet implemented.
- Markdown/PDF report generation is planned.
- The Docker Compose setup is for development: it uses Django's development server and a default database password.
