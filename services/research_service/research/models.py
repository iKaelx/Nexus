import uuid

from django.db import models


class ResearchJob(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PLANNING = 'PLANNING', 'Planning'
        SEARCHING = 'SEARCHING', 'Searching'
        ANALYZING = 'ANALYZING', 'Analyzing'
        VERIFYING = 'VERIFYING', 'Verifying'
        WRITING = 'WRITING', 'Writing'
        COMPLETED = 'COMPLETED', 'Completed'
        FAILED = 'FAILED', 'Failed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.PositiveBigIntegerField(db_index=True)
    query = models.CharField(max_length=1000)
    instructions = models.TextField(blank=True)
    depth = models.CharField(max_length=20, default='standard')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    progress = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ('-created_at',)
        indexes = [models.Index(fields=('user_id', '-created_at'))]


class ResearchSubtask(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        RUNNING = 'RUNNING', 'Running'
        COMPLETED = 'COMPLETED', 'Completed'
        FAILED = 'FAILED', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    research_job = models.ForeignKey(ResearchJob, related_name='subtasks', on_delete=models.CASCADE)
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    assigned_agent = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Source(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    research_job = models.ForeignKey(ResearchJob, related_name='sources', on_delete=models.CASCADE)
    title = models.CharField(max_length=500)
    url = models.URLField(max_length=2000)
    domain = models.CharField(max_length=255)
    snippet = models.TextField(blank=True)
    extracted_content = models.TextField(blank=True)
    published_date = models.DateTimeField(null=True, blank=True)
    retrieved_at = models.DateTimeField(auto_now_add=True)


class ResearchFinding(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    research_job = models.ForeignKey(ResearchJob, related_name='findings', on_delete=models.CASCADE)
    content = models.TextField()
    finding_type = models.CharField(max_length=100, default='finding')
    source_references = models.JSONField(default=list, blank=True)
    confidence = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)


class ResearchReport(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    research_job = models.OneToOneField(ResearchJob, related_name='report', on_delete=models.CASCADE)
    title = models.CharField(max_length=500)
    executive_summary = models.TextField(blank=True)
    content_markdown = models.TextField(blank=True)
    pdf_file = models.FileField(upload_to='reports/', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
