from django.urls import path

from .views import (
    HealthView,
    ResearchJobCancelView,
    ResearchJobDetailView,
    ResearchJobListView,
    ResearchJobProgressView,
    ResearchJobReportView,
)

urlpatterns = [
    path('health/', HealthView.as_view()),
    path('research/', ResearchJobListView.as_view()),
    path('research/<uuid:research_id>/', ResearchJobDetailView.as_view()),
    path('research/<uuid:research_id>/cancel/', ResearchJobCancelView.as_view()),
    path('research/<uuid:research_id>/progress/', ResearchJobProgressView.as_view()),
    path('research/<uuid:research_id>/report/', ResearchJobReportView.as_view()),
]
