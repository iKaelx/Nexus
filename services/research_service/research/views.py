import httpx
from django.conf import settings
from django.utils import timezone
from kombu.exceptions import OperationalError
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ResearchJob
from .serializers import ResearchJobSerializer
from .tasks import execute_research_job


class HealthView(APIView):
    permission_classes = (permissions.AllowAny,)

    def get(self, request):
        return Response({'status': 'ok', 'service': 'research_service'})


class ResearchJobListView(APIView):
    def get(self, request):
        jobs = ResearchJob.objects.filter(user_id=request.user.id)
        return Response(ResearchJobSerializer(jobs, many=True).data)

    def post(self, request):
        serializer = ResearchJobSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        job = serializer.save(user_id=request.user.id)
        try:
            execute_research_job.delay(str(job.id))
        except OperationalError as exc:
            job.status = ResearchJob.Status.FAILED
            job.error_message = f'Could not queue research job: {exc}'
            job.completed_at = timezone.now()
            job.save(update_fields=('status', 'error_message', 'completed_at'))
            return Response(
                {'detail': job.error_message},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(ResearchJobSerializer(job).data, status=status.HTTP_201_CREATED)


class ResearchJobDetailView(APIView):
    def get_object(self, request, research_id):
        try:
            return ResearchJob.objects.get(id=research_id, user_id=request.user.id)
        except ResearchJob.DoesNotExist:
            return None

    def get(self, request, research_id):
        job = self.get_object(request, research_id)
        if job is None:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(ResearchJobSerializer(job).data)


class ResearchJobCancelView(APIView):
    def post(self, request, research_id):
        try:
            job = ResearchJob.objects.get(id=research_id, user_id=request.user.id)
        except ResearchJob.DoesNotExist:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        if job.status not in (
            ResearchJob.Status.COMPLETED,
            ResearchJob.Status.FAILED,
            ResearchJob.Status.CANCELLED,
        ):
            job.status = ResearchJob.Status.CANCELLED
            job.completed_at = timezone.now()
            job.save(update_fields=('status', 'completed_at'))
        return Response(ResearchJobSerializer(job).data)


class ResearchJobProgressView(APIView):
    def get(self, request, research_id):
        try:
            job = ResearchJob.objects.get(id=research_id, user_id=request.user.id)
        except ResearchJob.DoesNotExist:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response({
            'status': job.status,
            'progress': job.progress,
            'error_message': job.error_message,
        })


class ResearchJobReportView(APIView):
    def get(self, request, research_id):
        try:
            job = ResearchJob.objects.get(id=research_id, user_id=request.user.id)
        except ResearchJob.DoesNotExist:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.get(f"{settings.REPORT_SERVICE_URL}/api/reports/{job.id}/")
            return Response(response.json(), status=response.status_code)
        except (httpx.RequestError, ValueError) as exc:
            return Response(
                {'detail': 'Report service unavailable', 'error': str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
