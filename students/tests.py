from datetime import date
from http.client import IncompleteRead
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import (
    AiChatMessage,
    Assignment,
    DirectMessage,
    EducationalMaterial,
    Grade,
    Notification,
    Recommendation,
    StudentProfile,
    Subject,
    TeacherProfile,
    Topic,
)
from .context_processors import nav_badges
from .services import clean_assistant_text, materials_for_recommendation


class CabinetFeatureTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user("teacher", password="teacher123", is_staff=True)
        self.student_user = User.objects.create_user("student", password="student123")
        self.student = StudentProfile.objects.create(
            user=self.student_user,
            full_name="Иван Петров",
            group="ИС-21",
            is_approved=True,
        )
        self.subject = Subject.objects.create(name="Математика")
        self.topic = Topic.objects.create(subject=self.subject, name="Логарифмы")
        self.physics = Subject.objects.create(name="Физика")
        self.mechanics = Topic.objects.create(subject=self.physics, name="Механика")
        self.math_teacher_profile = TeacherProfile.objects.create(
            user=self.teacher,
            full_name="Учитель математики",
            is_approved=True,
        )
        self.math_teacher_profile.subjects.add(self.subject)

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

    def test_student_registration_creates_profile_and_waits_for_approval(self):
        response = self.client.post(
            reverse("register_student"),
            {
                "username": "new_student",
                "email": "student@example.com",
                "full_name": "Новый Студент",
                "group": "ИС-23",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )

        self.assertRedirects(response, reverse("student_pending"))
        user = User.objects.get(username="new_student")
        self.assertTrue(StudentProfile.objects.filter(user=user, full_name="Новый Студент", group="ИС-23").exists())
        self.assertFalse(user.student_profile.is_approved)
        self.assertTrue(user.groups.filter(name="Студент").exists())

    def test_unapproved_student_cannot_open_grades(self):
        user = User.objects.create_user("waiting_student", password="student123")
        StudentProfile.objects.create(user=user, full_name="Ожидающий Студент", group="ИС-23", is_approved=False)
        self.client.force_login(user)

        response = self.client.get(reverse("grades"))

        self.assertRedirects(response, reverse("student_pending"))

    def test_teacher_registration_waits_for_admin_approval(self):
        response = self.client.post(
            reverse("register_teacher"),
            {
                "username": "new_teacher",
                "email": "teacher@example.com",
                "full_name": "Новый Преподаватель",
                "subjects": [self.subject.id],
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )

        self.assertRedirects(response, reverse("teacher_pending"))
        user = User.objects.get(username="new_teacher")
        profile = TeacherProfile.objects.get(user=user)
        self.assertFalse(profile.is_approved)
        self.assertTrue(user.groups.filter(name="Преподаватель").exists())
        self.assertTrue(profile.subjects.filter(id=self.subject.id).exists())

    def test_unapproved_teacher_cannot_create_grade(self):
        teacher = User.objects.create_user("waiting_teacher", password="teacher123")
        profile = TeacherProfile.objects.create(user=teacher, full_name="Ожидающий преподаватель")
        profile.subjects.add(self.subject)
        self.client.force_login(teacher)

        response = self.client.get(reverse("teacher_grade_create"))

        self.assertRedirects(response, reverse("teacher_pending"))

    def test_teacher_cannot_grade_another_subject(self):
        physics_teacher = User.objects.create_user("physics_teacher", password="teacher123", is_staff=True)
        profile = TeacherProfile.objects.create(user=physics_teacher, full_name="Учитель физики")
        profile.subjects.add(self.physics)
        self.client.force_login(physics_teacher)

        response = self.client.post(
            reverse("teacher_grade_create"),
            {
                "student": self.student.id,
                "subject": self.subject.id,
                "topic": self.topic.id,
                "value": 2,
                "assessment_type": Grade.TEST,
                "reason": "Попытка поставить оценку по математике",
                "date": date.today().isoformat(),
                "comment": "",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Вашего варианта нет среди допустимых значений.")
        self.assertFalse(Grade.objects.filter(student=self.student, subject=self.subject).exists())

    def test_teacher_dashboard_does_not_show_student_recommendations(self):
        Recommendation.objects.create(
            student=self.student,
            topic=self.topic,
            text="Повторите тему.",
            priority=Recommendation.HIGH,
        )
        self.client.force_login(self.teacher)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Последние рекомендации")
        self.assertNotContains(response, "Активные рекомендации")
        self.assertNotContains(response, "Повторите тему.")
        self.assertNotContains(response, 'href="/recommendations/"')

    def test_registered_teacher_nav_does_not_show_student_sections(self):
        teacher = User.objects.create_user("registered_teacher", password="teacher123")
        profile = TeacherProfile.objects.create(
            user=teacher,
            full_name="Зарегистрированный преподаватель",
            is_approved=True,
        )
        profile.subjects.add(self.subject)
        self.client.force_login(teacher)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'href="/assistant/"')
        self.assertNotContains(response, 'href="/recommendations/"')

    def test_teacher_cannot_open_recommendations_page(self):
        self.client.force_login(self.teacher)

        recommendations_response = self.client.get(reverse("recommendations"))

        self.assertRedirects(recommendations_response, reverse("dashboard"))

    def test_teacher_notifications_show_only_teacher_messages(self):
        Recommendation.objects.create(
            student=self.student,
            topic=self.topic,
            text="Повторите тему.",
            priority=Recommendation.HIGH,
        )
        Notification.objects.create(student=self.student, text="Студенческая рекомендация")
        Notification.objects.create(recipient=self.teacher, text="Личное уведомление учителя")
        self.client.force_login(self.teacher)

        response = self.client.get(reverse("notifications"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Личное уведомление учителя")
        self.assertNotContains(response, "Студенческая рекомендация")

    def test_student_can_send_message_to_teacher(self):
        self.client.force_login(self.student_user)

        response = self.client.post(
            reverse("chat_with_teacher", kwargs={"teacher_id": self.math_teacher_profile.id}),
            {
                "text": "Здравствуйте, объясните логарифмы.",
            },
        )

        self.assertRedirects(response, reverse("chat_with_teacher", kwargs={"teacher_id": self.math_teacher_profile.id}))
        message = DirectMessage.objects.get()
        self.assertEqual(message.student, self.student)
        self.assertEqual(message.teacher, self.math_teacher_profile)
        self.assertEqual(message.sender, self.student_user)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.teacher,
                text__contains="Новое сообщение от студента Иван Петров",
            ).exists()
        )

    def test_teacher_message_creates_student_notification(self):
        self.client.force_login(self.teacher)

        response = self.client.post(
            reverse("chat_with_student", kwargs={"student_id": self.student.id}),
            {
                "text": "Здравствуйте, посмотрите задание.",
            },
        )

        self.assertRedirects(response, reverse("chat_with_student", kwargs={"student_id": self.student.id}))
        self.assertTrue(
            Notification.objects.filter(
                student=self.student,
                text__contains="Новое сообщение от преподавателя",
            ).exists()
        )

    def test_assignment_submit_and_grade_flow(self):
        self.client.force_login(self.teacher)
        task_file = SimpleUploadedFile("task.txt", b"Do homework", content_type="text/plain")

        create_response = self.client.post(
            reverse("assignment_create"),
            {
                "student": self.student.id,
                "subject": self.subject.id,
                "topic": self.topic.id,
                "title": "Домашняя работа по логарифмам",
                "description": "Решить задания из файла.",
                "due_date": date.today().isoformat(),
                "teacher_file": task_file,
            },
        )

        self.assertRedirects(create_response, reverse("assignments"))
        assignment = Assignment.objects.get()
        self.assertEqual(assignment.status, Assignment.ASSIGNED)
        self.assertTrue(assignment.teacher_file)

        self.client.force_login(self.student_user)
        answer_file = SimpleUploadedFile("answer.txt", b"My answer", content_type="text/plain")
        submit_response = self.client.post(
            reverse("assignment_submit", kwargs={"pk": assignment.pk}),
            {
                "student_file": answer_file,
                "student_comment": "Готово",
            },
        )

        self.assertRedirects(submit_response, reverse("assignments"))
        assignment.refresh_from_db()
        self.assertEqual(assignment.status, Assignment.SUBMITTED)
        self.assertTrue(assignment.student_file)

        self.client.force_login(self.teacher)
        grade_response = self.client.post(
            reverse("assignment_grade", kwargs={"pk": assignment.pk}),
            {
                "value": 5,
                "reason": "Домашняя работа выполнена верно",
                "comment": "Хорошо",
            },
        )

        self.assertRedirects(grade_response, reverse("assignments"))
        assignment.refresh_from_db()
        self.assertEqual(assignment.status, Assignment.GRADED)
        self.assertEqual(assignment.grade.value, 5)
        self.assertEqual(assignment.grade.assessment_type, Grade.HOMEWORK)

    def test_student_nav_badges_count_unread_items(self):
        Assignment.objects.create(
            student=self.student,
            teacher=self.math_teacher_profile,
            subject=self.subject,
            topic=self.topic,
            title="Домашняя работа",
            description="Решить задания.",
        )
        DirectMessage.objects.create(
            student=self.student,
            teacher=self.math_teacher_profile,
            sender=self.teacher,
            text="Посмотрите задание.",
        )
        Notification.objects.create(student=self.student, text="Вам выставлена оценка 5.")
        request = type("Request", (), {"user": self.student_user})()

        badges = nav_badges(request)["nav_badges"]

        self.assertEqual(badges["assignments"], 1)
        self.assertEqual(badges["chat"], 1)
        self.assertEqual(badges["grades"], 1)
        self.assertEqual(badges["dashboard"], 0)

    def test_teacher_nav_badges_count_unread_items(self):
        Assignment.objects.create(
            student=self.student,
            teacher=self.math_teacher_profile,
            subject=self.subject,
            topic=self.topic,
            title="Домашняя работа",
            description="Решить задания.",
            status=Assignment.SUBMITTED,
        )
        DirectMessage.objects.create(
            student=self.student,
            teacher=self.math_teacher_profile,
            sender=self.student_user,
            text="Я отправил работу.",
        )
        Notification.objects.create(recipient=self.teacher, text="Новое сообщение от студента.")
        request = type("Request", (), {"user": self.teacher})()

        badges = nav_badges(request)["nav_badges"]

        self.assertEqual(badges["assignments"], 1)
        self.assertEqual(badges["chat"], 1)
        self.assertEqual(badges["dashboard"], 0)

    def test_grades_page_marks_grade_notifications_as_read(self):
        Notification.objects.create(student=self.student, text="Вам выставлена оценка 5.")
        self.client.force_login(self.student_user)

        response = self.client.get(reverse("grades"))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            Notification.objects.filter(student=self.student, is_read=False, text__icontains="оцен").exists()
        )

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

    def test_clean_assistant_text_removes_markdown_markup(self):
        text = clean_assistant_text(
            "### 1. Короткое определение\n"
            "**SELECT** — это SQL-команда.\n\n"
            "- Пример: `SELECT * FROM students;`"
        )

        self.assertNotIn("###", text)
        self.assertNotIn("**", text)
        self.assertNotIn("`", text)
        self.assertEqual(
            text,
            "1. Короткое определение\nSELECT — это SQL-команда.\nПример: SELECT * FROM students;",
        )

    def test_recommendation_has_at_least_three_materials_with_fallbacks(self):
        recommendation = Recommendation.objects.create(
            student=self.student,
            topic=self.topic,
            text="Повторите тему.",
            priority=Recommendation.HIGH,
        )
        EducationalMaterial.objects.create(
            topic=self.topic,
            title="Логарифмы",
            description="Базовый материал.",
            link="https://ru.wikipedia.org/wiki/Логарифм",
            material_type=EducationalMaterial.ARTICLE,
            is_verified=True,
        )

        materials = materials_for_recommendation(recommendation)

        self.assertGreaterEqual(len(materials), 3)
        self.assertTrue(any(material["is_theory"] for material in materials))
        self.assertTrue(all(material["link"].startswith("https://") for material in materials))

    def test_recommendation_adds_theory_when_topic_has_only_practice(self):
        recommendation = Recommendation.objects.create(
            student=self.student,
            topic=self.topic,
            text="Повторите тему.",
            priority=Recommendation.HIGH,
        )
        EducationalMaterial.objects.create(
            topic=self.topic,
            title="Тренажер",
            description="Практические задания.",
            link="https://mathb-ege.sdamgia.ru/",
            material_type=EducationalMaterial.PRACTICE,
            is_verified=True,
        )

        materials = materials_for_recommendation(recommendation)

        self.assertGreaterEqual(len(materials), 3)
        self.assertTrue(materials[0]["is_theory"])
