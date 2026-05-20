from datetime import date
from http.client import IncompleteRead
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import AiChatMessage, Grade, Notification, Recommendation, StudentProfile, Subject, Topic


class CabinetFeatureTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user("teacher", password="teacher123", is_staff=True)
        self.student_user = User.objects.create_user("student", password="student123")
        self.student = StudentProfile.objects.create(
            user=self.student_user,
            full_name="Иван Петров",
            group="ИС-21",
        )
        self.subject = Subject.objects.create(name="Математика")
        self.topic = Topic.objects.create(subject=self.subject, name="Логарифмы")

    def test_teacher_can_create_grade_and_student_gets_recommendation(self):
        self.client.force_login(self.teacher)

        response = self.client.post(
            reverse("teacher_grade_create"),
            {
                "student": self.student.id,
                "subject": self.subject.id,
                "topic": self.topic.id,
                "value": 2,
                "assessment_type": Grade.TEST,
                "reason": "Тест по свойствам логарифмов",
                "date": date.today().isoformat(),
                "comment": "Нужно повторить свойства",
            },
        )

        self.assertRedirects(response, reverse("grades"))
        grade = Grade.objects.get(student=self.student)
        self.assertEqual(grade.teacher, self.teacher)
        self.assertEqual(grade.reason, "Тест по свойствам логарифмов")
        self.assertTrue(Notification.objects.filter(student=self.student, text__contains="оценка 2").exists())
        self.assertTrue(Recommendation.objects.filter(student=self.student, topic=self.topic).exists())

    def test_student_cannot_open_teacher_grade_form(self):
        self.client.force_login(self.student_user)

        response = self.client.get(reverse("teacher_grade_create"))

        self.assertRedirects(response, reverse("dashboard"))

    @override_settings(AI_PROVIDER="openrouter", OPENROUTER_API_KEY="")
    def test_student_assistant_saves_question_and_configuration_message(self):
        self.client.force_login(self.student_user)

        response = self.client.post(
            reverse("assistant"),
            {
                "topic": "",
                "question": "Объясни логарифмы простыми словами",
            },
        )

        self.assertRedirects(response, reverse("assistant"))
        self.assertEqual(AiChatMessage.objects.count(), 0)

    def test_student_can_clear_assistant_history(self):
        self.client.force_login(self.student_user)
        session = self.student.ai_chat_sessions.create(title="Учебный ассистент")
        AiChatMessage.objects.create(session=session, role=AiChatMessage.USER, content="Вопрос")
        AiChatMessage.objects.create(session=session, role=AiChatMessage.ASSISTANT, content="Ответ")

        response = self.client.post(reverse("assistant"), {"action": "clear_history"})

        self.assertRedirects(response, reverse("assistant"))
        self.assertEqual(AiChatMessage.objects.count(), 0)

    @override_settings(
        AI_PROVIDER="openrouter",
        OPENROUTER_API_KEY="test-key",
        OPENROUTER_MODEL="openrouter/free",
        OPENROUTER_FALLBACK_MODELS=[],
    )
    @patch("students.services._ask_single_chat_completion_model")
    def test_incomplete_ai_response_does_not_crash_assistant(self, mocked_request):
        mocked_request.side_effect = IncompleteRead(b"partial")
        self.client.force_login(self.student_user)

        response = self.client.post(
            reverse("assistant"),
            {
                "topic": "",
                "question": "Объясни логарифмы",
            },
        )

        self.assertRedirects(response, reverse("assistant"))
        self.assertEqual(AiChatMessage.objects.count(), 0)
        self.assertEqual(mocked_request.call_count, 2)
