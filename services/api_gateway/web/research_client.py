"""Server-side client the web GUI uses to talk to the Research Service.

The browser signs in with a Django session. For each call, the GUI mints a
short-lived JWT for the signed-in user, so the Research Service sees exactly
the same identity it would see for a CLI request. CLI and GUI therefore share
accounts and research history.
"""
from typing import Any

import httpx
from django.conf import settings
from rest_framework_simplejwt.tokens import AccessToken

TERMINAL_STATUSES = frozenset({'COMPLETED', 'FAILED', 'CANCELLED'})


class ResearchServiceError(Exception):
    """Raised when the Research Service is unreachable or rejects a request."""

    def __init__(self, message: str, status_code: int | None = None, body: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


class ResearchClient:
    def __init__(self, user, timeout: float = 10.0):
        self.user = user
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        token = AccessToken.for_user(self.user)
        return {'Authorization': f'Bearer {token}'}

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        url = f"{settings.RESEARCH_SERVICE_URL.rstrip('/')}{path}"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.request(method, url, json=payload, headers=self._headers())
        except httpx.RequestError as exc:
            raise ResearchServiceError(
                'The research service is unavailable. Please try again in a moment.',
            ) from exc

        try:
            body = response.json() if response.content else None
        except ValueError:
            body = None

        if response.is_error:
            raise ResearchServiceError(
                _error_message(response.status_code, body),
                status_code=response.status_code,
                body=body,
            )
        return body

    def list_jobs(self) -> list[dict[str, Any]]:
        return self._request('GET', '/api/research/') or []

    def create_job(self, query: str, depth: str) -> dict[str, Any]:
        return self._request('POST', '/api/research/', {'query': query, 'depth': depth})

    def get_job(self, research_id) -> dict[str, Any]:
        return self._request('GET', f'/api/research/{research_id}/')

    def get_progress(self, research_id) -> dict[str, Any]:
        return self._request('GET', f'/api/research/{research_id}/progress/')

    def get_report(self, research_id) -> dict[str, Any]:
        return self._request('GET', f'/api/research/{research_id}/report/')

    def cancel_job(self, research_id) -> dict[str, Any]:
        return self._request('POST', f'/api/research/{research_id}/cancel/', {})


def _error_message(status_code: int, body: Any) -> str:
    if isinstance(body, dict):
        if 'detail' in body:
            return str(body['detail'])
        parts = []
        for field, errors in body.items():
            if isinstance(errors, list):
                errors = ' '.join(str(error) for error in errors)
            parts.append(f'{field}: {errors}')
        if parts:
            return '; '.join(parts)
    return f'The research service returned an error (HTTP {status_code}).'
