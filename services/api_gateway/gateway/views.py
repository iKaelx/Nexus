import httpx
from django.conf import settings
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    permission_classes = (permissions.AllowAny,)

    def get(self, request):
        return Response({'status': 'ok', 'service': 'api_gateway'})


def proxy(method, path, request, payload=None):
    headers = {}
    authorization = request.headers.get('Authorization')
    if authorization:
        headers['Authorization'] = authorization
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.request(
                method,
                f"{settings.RESEARCH_SERVICE_URL}{path}",
                json=payload,
                headers=headers,
            )
        try:
            body = response.json()
        except ValueError:
            if response.headers.get('content-type', '').startswith('text/html'):
                body = {
                    'detail': (
                        f'Research service returned an HTML error (HTTP {response.status_code}). '
                        'Check the research service logs.'
                    ),
                }
            else:
                body = {'detail': response.text}
        return Response(body, status=response.status_code)
    except httpx.RequestError as exc:
        return Response(
            {'detail': 'Research service unavailable', 'error': str(exc)},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class ResearchProxyView(APIView):
    def get(self, request):
        return proxy('GET', '/api/research/', request)

    def post(self, request):
        return proxy('POST', '/api/research/', request, request.data)


class ResearchProxyDetailView(APIView):
    def get(self, request, research_id):
        action = request.resolver_match.url_name if request.resolver_match else None
        path = request.path.split('/api', 1)[1]
        return proxy('GET', f"/api{path}", request)

    def post(self, request, research_id):
        action = request.path.rstrip('/').split('/')[-1]
        if action == str(research_id):
            action = 'cancel'
        return proxy('POST', f"/api/research/{research_id}/{action}/", request, request.data)
