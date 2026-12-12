from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = 'web'

urlpatterns = [
    path('', views.new_research, name='new_research'),
    path('library/', views.library, name='library'),
    path('login/', auth_views.LoginView.as_view(redirect_authenticated_user=True), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('register/', views.register, name='register'),
    path('research/<uuid:research_id>/', views.research_detail, name='research_detail'),
    path('research/<uuid:research_id>/progress/', views.research_progress, name='research_progress'),
    path('research/<uuid:research_id>/cancel/', views.research_cancel, name='research_cancel'),
]
