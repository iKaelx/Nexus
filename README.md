# NEXUS SEARCH

NEXUS SEARCH is a Django microservices research platform with JWT authentication,
REST service-to-service communication, mockable search/report providers, and a
planned LangGraph/Celery research engine.

## Services

- `api_gateway`: public REST entry point and JWT authentication
- `research_service`: research jobs and user-isolated research history
- `search_service`: normalized search provider interface with mock mode
- `report_service`: report preview and future Markdown/PDF generation

## Local setup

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

Use Docker Compose:

```bash
cp .env.example .env
docker compose up --build
```

`docker compose up --build` stays attached to the logs. To run it in the
background instead, use `docker compose up --build -d`. Run `docker compose
down` separately when you want to stop the services.

## CLI

Install the CLI into the project virtual environment:

```bash
.venv/bin/pip install -e ./cli
nexus health
nexus register
```

Then submit and follow a job:

```bash
nexus research "Your research question" --depth standard
nexus research AI Agents --depth quick
nexus list
nexus progress JOB_ID
nexus result JOB_ID
```

The CLI stores its API token in `~/.config/nexus-search/config.json`.
Expired access tokens are refreshed automatically when possible.
The worker runs a LangGraph workflow that searches configured providers and
saves a cited source-excerpt report. Mock search mode returns no sources rather
than inventing them. LLM-based synthesis and independent factual verification
are not yet implemented.

For live web sources, set `SEARCH_PROVIDER=tavily` and provide `TAVILY_API_KEY`
in the ignored `.env` file. With `SEARCH_PROVIDER=mock`, jobs complete with an
explicit no-sources report.

## Main API

- `POST /api/auth/register/`
- `POST /api/auth/login/`
- `GET /api/auth/me/`
- `POST /api/research/`
- `GET /api/research/`
- `GET /api/research/{id}/`
- `POST /api/research/{id}/cancel/`
- `GET /api/research/{id}/progress/`
- `GET /api/research/{id}/report/`
- `GET /api/health/`
