from django.urls import path

from .views import HealthView, SearchView

urlpatterns = [
    path('health/', HealthView.as_view()),
    path('search/', SearchView.as_view()),
]
