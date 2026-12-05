import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from rest_framework import status
from rest_framework.exceptions import APIException


class SearchProviderError(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = 'The configured search provider failed.'
    default_code = 'search_provider_error'


def search_web(queries: list[str]) -> tuple[str, list[dict[str, str | None]]]:
    provider = os.getenv('SEARCH_PROVIDER', 'mock').lower()
    if provider == 'mock':
        return provider, []
    if provider != 'tavily':
        raise APIException(f'Unsupported SEARCH_PROVIDER: {provider}')

    api_key = os.getenv('TAVILY_API_KEY')
    if not api_key:
        raise APIException('TAVILY_API_KEY is required when SEARCH_PROVIDER=tavily.')

    results: list[dict[str, str | None]] = []
    seen_urls: set[str] = set()
    try:
        for query in queries:
            request = Request(
                'https://api.tavily.com/search',
                data=json.dumps({
                    'api_key': api_key,
                    'query': query,
                    'search_depth': 'advanced',
                    'max_results': 5,
                    'include_answer': False,
                    'include_raw_content': True,
                }).encode(),
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with urlopen(request, timeout=20.0) as response:
                payload = json.load(response)
            for item in payload.get('results', []):
                parsed = urlparse(item.get('url', ''))
                if parsed.scheme not in {'http', 'https'} or not parsed.hostname:
                    continue
                url = parsed.geturl()
                if len(url) > 2000 or url in seen_urls:
                    continue
                seen_urls.add(url)
                snippet = item.get('content') or ''
                results.append({
                    'title': item.get('title') or parsed.hostname,
                    'url': url,
                    'domain': parsed.hostname,
                    'snippet': snippet,
                    'content': item.get('raw_content') or snippet,
                    'published_date': item.get('published_date'),
                })
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        raise SearchProviderError(f'Tavily search failed: {exc}') from exc

    return provider, results
