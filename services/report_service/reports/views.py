from rest_framework import permissions
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Report


class HealthView(APIView):
    permission_classes = (permissions.AllowAny,)

    def get(self, request):
        return Response({'status': 'ok', 'service': 'report_service'})


class ReportPreviewView(APIView):
    class WriteSerializer(serializers.Serializer):
        research_id = serializers.UUIDField()
        title = serializers.CharField(max_length=500)
        executive_summary = serializers.CharField(allow_blank=True)
        content_markdown = serializers.CharField(allow_blank=True)
        sources = serializers.ListField(child=serializers.DictField(), required=False)

    def get(self, request, research_id):
        try:
            report = Report.objects.get(research_id=research_id)
        except Report.DoesNotExist:
            return Response({'detail': 'Report not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response({
            'research_id': str(report.research_id),
            'title': report.title,
            'executive_summary': report.executive_summary,
            'content_markdown': report.content_markdown,
            'sources': report.sources,
            'created_at': report.created_at,
            'updated_at': report.updated_at,
        })

    def post(self, request):
        serializer = self.WriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        report, created = Report.objects.update_or_create(
            research_id=serializer.validated_data['research_id'],
            defaults={
                'title': serializer.validated_data['title'],
                'executive_summary': serializer.validated_data['executive_summary'],
                'content_markdown': serializer.validated_data['content_markdown'],
                'sources': serializer.validated_data.get('sources', []),
            },
        )
        return Response(
            {'research_id': str(report.research_id), 'created': created},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
