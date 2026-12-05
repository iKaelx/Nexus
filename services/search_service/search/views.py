from datetime import datetime, timezone

from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .providers import search_web


class HealthView(APIView):
    permission_classes = (permissions.AllowAny,)

    def get(self, request):
        return Response({'status': 'ok', 'service': 'search_service'})


class SearchView(APIView):
    permission_classes = (permissions.AllowAny,)

    def post(self, request):
        queries = request.data.get('queries', [])
        if isinstance(queries, str):
            queries = [queries]
        if not isinstance(queries, list) or not all(isinstance(query, str) for query in queries):
            return Response({'detail': 'queries must be a string or a list of strings.'}, status=400)
        provider, results = search_web([query.strip() for query in queries[:10] if query.strip()])
        retrieved_at = datetime.now(timezone.utc).isoformat()
        normalized = [
            {**result, 'retrieved_at': retrieved_at}
            for result in results
        ]
        return Response({'provider': provider, 'queries': queries, 'results': normalized})
