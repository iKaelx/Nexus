from typing import Any

import httpx
from django.conf import settings


def search_sources(queries: list[str]) -> tuple[str, list[dict[str, Any]]]:
    response = httpx.post(
        f'{settings.SEARCH_SERVICE_URL}/api/search/',
        json={'queries': queries},
        timeout=60.0,
    )
    response.raise_for_status()
    payload = response.json()
    return payload['provider'], payload['results']
