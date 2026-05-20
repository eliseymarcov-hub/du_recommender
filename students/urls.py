from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("login/", LoginView.as_view(template_name="students/login.html"), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("grades/", views.grades, name="grades"),
    path("teacher/grades/add/", views.teacher_grade_create, name="teacher_grade_create"),
    path("teacher/grades/<int:pk>/edit/", views.teacher_grade_edit, name="teacher_grade_edit"),
    path("recommendations/", views.recommendations, name="recommendations"),
    path("recommendations/<int:pk>/complete/", views.complete_recommendation, name="complete_recommendation"),
    path("materials/", views.materials, name="materials"),
    path("notifications/", views.notifications, name="notifications"),
    path("assistant/", views.assistant, name="assistant"),
]
