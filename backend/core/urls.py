from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('api/home/', views.home_view, name='home_api'),
    path('api/v1/feedback/', views.feedback_view, name='feedback_api'),
]