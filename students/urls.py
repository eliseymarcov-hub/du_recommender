from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("login/", LoginView.as_view(template_name="students/login.html"), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("register/", views.register_choice, name="register"),
    path("register/student/", views.register_student, name="register_student"),
    path("register/teacher/", views.register_teacher, name="register_teacher"),
    path("student/pending/", views.student_pending, name="student_pending"),
    path("teacher/pending/", views.teacher_pending, name="teacher_pending"),
    path("grades/", views.grades, name="grades"),
    path("teacher/grades/add/", views.teacher_grade_create, name="teacher_grade_create"),
    path("teacher/grades/<int:pk>/edit/", views.teacher_grade_edit, name="teacher_grade_edit"),
    path("recommendations/", views.recommendations, name="recommendations"),
    path("recommendations/<int:pk>/complete/", views.complete_recommendation, name="complete_recommendation"),
    path("materials/", views.materials, name="materials"),
    path("notifications/", views.notifications, name="notifications"),
    path("assistant/", views.assistant, name="assistant"),
    path("chat/", views.chat_contacts, name="chat_contacts"),
    path("chat/teacher/<int:teacher_id>/", views.chat_with_teacher, name="chat_with_teacher"),
    path("chat/student/<int:student_id>/", views.chat_with_student, name="chat_with_student"),
    path("assignments/", views.assignments, name="assignments"),
    path("assignments/create/", views.assignment_create, name="assignment_create"),
    path("assignments/<int:pk>/submit/", views.assignment_submit, name="assignment_submit"),
    path("assignments/<int:pk>/grade/", views.assignment_grade, name="assignment_grade"),
]
