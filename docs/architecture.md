# NEXUS SEARCH Architecture

The public API Gateway owns authentication and routes browser/CLI requests.
The Research Service owns research jobs and user isolation. The Search Service
owns provider integration and result normalization. The Report Service owns
structured report generation and exports.

## Communication

Browser and CLI clients communicate only with the API Gateway. The gateway
uses HTTPX to forward authenticated research requests to the Research Service.
The Research Service will call the Search and Report services through REST APIs.
Celery and Redis provide background execution in later phases.

## Data ownership

The gateway owns Django authentication users. The Research Service stores
jobs, subtasks, sources, findings, and reports. Provider services own their
own provider/runtime data. The repository starts with SQLite for local testing
and switches to PostgreSQL when `POSTGRES_HOST` is configured.
