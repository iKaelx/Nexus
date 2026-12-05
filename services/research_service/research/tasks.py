import logging

from celery import shared_task
from django.utils import timezone

from research.models import ResearchJob
from workflows.research_graph import ResearchCancelled, build_research_graph

logger = logging.getLogger(__name__)


@shared_task(name='research.execute_research_job')
def execute_research_job(job_id: str) -> None:
    try:
        job = ResearchJob.objects.get(id=job_id)
        if job.status in (
            ResearchJob.Status.COMPLETED,
            ResearchJob.Status.FAILED,
            ResearchJob.Status.CANCELLED,
        ):
            return
        build_research_graph().invoke({
            'job_id': str(job.id),
            'query': job.query,
            'depth': job.depth,
        })
        job.refresh_from_db()
        if job.status != ResearchJob.Status.CANCELLED:
            job.status = ResearchJob.Status.COMPLETED
            job.progress = 100
            job.completed_at = timezone.now()
            job.save(update_fields=('status', 'progress', 'completed_at'))
    except ResearchCancelled:
        return
    except Exception as exc:
        logger.exception('Research job %s failed', job_id)
        ResearchJob.objects.filter(id=job_id).exclude(
            status=ResearchJob.Status.CANCELLED,
        ).update(
            status=ResearchJob.Status.FAILED,
            error_message=str(exc)[:4000],
            completed_at=timezone.now(),
        )
        raise
