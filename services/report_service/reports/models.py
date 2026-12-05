from django.db import models


class Report(models.Model):
    research_id = models.UUIDField(primary_key=True)
    title = models.CharField(max_length=500)
    executive_summary = models.TextField()
    content_markdown = models.TextField()
    sources = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-updated_at',)
