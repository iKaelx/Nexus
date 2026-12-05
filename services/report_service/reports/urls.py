from django.urls import path

from .views import HealthView, ReportPreviewView

urlpatterns = [
    path('health/', HealthView.as_view()),
    path('reports/', ReportPreviewView.as_view()),
    path('reports/<uuid:research_id>/', ReportPreviewView.as_view()),
]
