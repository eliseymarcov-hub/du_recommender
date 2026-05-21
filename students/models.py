from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class StudentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="student_profile")
    full_name = models.CharField("ФИО", max_length=150)
    group = models.CharField("Группа", max_length=50)
    is_approved = models.BooleanField("Подтвержден администратором", default=False)

    class Meta:
        verbose_name = "Профиль студента"
        verbose_name_plural = "Профили студентов"

    def __str__(self):
        return f"{self.full_name} ({self.group})"


class Subject(models.Model):
    name = models.CharField("Название дисциплины", max_length=120, unique=True)

    class Meta:
        verbose_name = "Дисциплина"
        verbose_name_plural = "Дисциплины"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Topic(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="topics", verbose_name="Дисциплина")
    name = models.CharField("Название темы", max_length=120)

    class Meta:
        verbose_name = "Тема"
        verbose_name_plural = "Темы"
        ordering = ["subject__name", "name"]
        constraints = [
            models.UniqueConstraint(fields=["subject", "name"], name="unique_topic_per_subject"),
        ]

    def __str__(self):
        return f"{self.subject}: {self.name}"


class TeacherProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="teacher_profile")
    full_name = models.CharField("ФИО", max_length=150)
    subjects = models.ManyToManyField(Subject, related_name="teachers", verbose_name="Дисциплины")
    is_approved = models.BooleanField("Подтвержден администратором", default=False)

    class Meta:
        verbose_name = "Профиль преподавателя"
        verbose_name_plural = "Профили преподавателей"
        ordering = ["full_name"]

    def __str__(self):
        return self.full_name


class Grade(models.Model):
    TEST = "test"
    CONTROL = "control"
    LAB = "lab"
    HOMEWORK = "homework"
    ORAL = "oral"
    PROJECT = "project"

    ASSESSMENT_TYPES = [
        (TEST, "Тест"),
        (CONTROL, "Контрольная работа"),
        (LAB, "Лабораторная работа"),
        (HOMEWORK, "Домашняя работа"),
        (ORAL, "Устный ответ"),
        (PROJECT, "Проект"),
    ]

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="grades",
        verbose_name="Студент",
    )
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="grades", verbose_name="Дисциплина")
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="grades", verbose_name="Тема")
    value = models.PositiveSmallIntegerField("Оценка")
    assessment_type = models.CharField("Тип работы", max_length=20, choices=ASSESSMENT_TYPES, default=TEST)
    reason = models.TextField("За что поставлена оценка", blank=True)
    date = models.DateField("Дата")
    comment = models.CharField("Комментарий", max_length=255, blank=True)
    teacher = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="grades_given",
        verbose_name="Преподаватель",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField("Дата создания", default=timezone.now)
    updated_at = models.DateTimeField("Дата обновления", default=timezone.now)

    class Meta:
        verbose_name = "Оценка"
        verbose_name_plural = "Оценки"
        ordering = ["-date", "subject__name", "topic__name"]

    def __str__(self):
        return f"{self.student.full_name}: {self.subject} / {self.topic.name} - {self.value}"


class DirectMessage(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="direct_messages",
        verbose_name="Студент",
    )
    teacher = models.ForeignKey(
        TeacherProfile,
        on_delete=models.CASCADE,
        related_name="direct_messages",
        verbose_name="Преподаватель",
    )
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_direct_messages", verbose_name="Отправитель")
    text = models.TextField("Сообщение")
    attachment = models.FileField("Файл", upload_to="chat/", blank=True)
    created_at = models.DateTimeField("Дата отправки", auto_now_add=True)
    is_read = models.BooleanField("Прочитано", default=False)

    class Meta:
        verbose_name = "Сообщение"
        verbose_name_plural = "Сообщения"
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.student.full_name} - {self.teacher.full_name}: {self.text[:40]}"


class Assignment(models.Model):
    ASSIGNED = "assigned"
    SUBMITTED = "submitted"
    GRADED = "graded"

    STATUSES = [
        (ASSIGNED, "Назначено"),
        (SUBMITTED, "Сдано"),
        (GRADED, "Оценено"),
    ]

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="assignments",
        verbose_name="Студент",
    )
    teacher = models.ForeignKey(
        TeacherProfile,
        on_delete=models.CASCADE,
        related_name="assignments",
        verbose_name="Преподаватель",
    )
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="assignments", verbose_name="Дисциплина")
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="assignments", verbose_name="Тема")
    title = models.CharField("Название задания", max_length=180)
    description = models.TextField("Требования и объяснение")
    due_date = models.DateField("Срок сдачи", null=True, blank=True)
    teacher_file = models.FileField("Файл задания", upload_to="assignments/tasks/", blank=True)
    student_file = models.FileField("Файл выполненного задания", upload_to="assignments/submissions/", blank=True)
    student_comment = models.TextField("Комментарий студента", blank=True)
    submitted_at = models.DateTimeField("Дата сдачи", null=True, blank=True)
    status = models.CharField("Статус", max_length=20, choices=STATUSES, default=ASSIGNED)
    grade = models.OneToOneField(
        Grade,
        on_delete=models.SET_NULL,
        related_name="assignment",
        verbose_name="Оценка",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    updated_at = models.DateTimeField("Дата обновления", auto_now=True)

    class Meta:
        verbose_name = "Домашнее задание"
        verbose_name_plural = "Домашние задания"
        ordering = ["status", "-created_at"]

    def __str__(self):
        return f"{self.title}: {self.student.full_name}"


class EducationalMaterial(models.Model):
    BOOK = "book"
    ARTICLE = "article"
    VIDEO = "video"
    TASKS = "tasks"
    PRACTICE = "practice"

    MATERIAL_TYPES = [
        (BOOK, "Учебник"),
        (ARTICLE, "Статья"),
        (VIDEO, "Видео"),
        (TASKS, "Сборник задач"),
        (PRACTICE, "Практические упражнения"),
    ]

    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="materials", verbose_name="Тема")
    title = models.CharField("Название", max_length=180)
    description = models.TextField("Описание")
    link = models.URLField("Ссылка")
    material_type = models.CharField("Тип материала", max_length=20, choices=MATERIAL_TYPES)
    is_verified = models.BooleanField("Ссылка проверена", default=True)
    last_checked_at = models.DateTimeField("Дата последней проверки", null=True, blank=True)
    status_code = models.PositiveSmallIntegerField("HTTP-статус", null=True, blank=True)

    class Meta:
        verbose_name = "Учебный материал"
        verbose_name_plural = "Учебные материалы"
        ordering = ["topic__subject__name", "topic__name", "material_type", "title"]

    def __str__(self):
        return f"{self.get_material_type_display()}: {self.title}"


class Recommendation(models.Model):
    HIGH = "high"
    MEDIUM = "medium"

    PRIORITIES = [
        (HIGH, "Высокий"),
        (MEDIUM, "Средний"),
    ]

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="recommendations",
        verbose_name="Студент",
    )
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="recommendations", verbose_name="Тема")
    text = models.TextField("Текст рекомендации")
    priority = models.CharField("Приоритет", max_length=20, choices=PRIORITIES)
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    is_completed = models.BooleanField("Выполнено", default=False)

    class Meta:
        verbose_name = "Рекомендация"
        verbose_name_plural = "Рекомендации"
        ordering = ["is_completed", "-created_at"]

    def __str__(self):
        return f"{self.student.full_name}: {self.topic.name} ({self.get_priority_display()})"


class Notification(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="Студент",
        null=True,
        blank=True,
    )
    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="Получатель",
        null=True,
        blank=True,
    )
    text = models.CharField("Текст", max_length=255)
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    is_read = models.BooleanField("Прочитано", default=False)

    class Meta:
        verbose_name = "Уведомление"
        verbose_name_plural = "Уведомления"
        ordering = ["is_read", "-created_at"]

    def __str__(self):
        return self.text


class AiChatSession(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="ai_chat_sessions",
        verbose_name="Студент",
    )
    topic = models.ForeignKey(
        Topic,
        on_delete=models.SET_NULL,
        related_name="ai_chat_sessions",
        verbose_name="Тема",
        null=True,
        blank=True,
    )
    title = models.CharField("Название диалога", max_length=180, blank=True)
    openai_previous_response_id = models.CharField("ID предыдущего ответа OpenAI", max_length=120, blank=True)
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    updated_at = models.DateTimeField("Дата обновления", auto_now=True)

    class Meta:
        verbose_name = "Диалог с ИИ-ассистентом"
        verbose_name_plural = "Диалоги с ИИ-ассистентом"
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title or f"Диалог {self.student.full_name}"


class AiChatMessage(models.Model):
    USER = "user"
    ASSISTANT = "assistant"

    ROLES = [
        (USER, "Студент"),
        (ASSISTANT, "ИИ-ассистент"),
    ]

    session = models.ForeignKey(
        AiChatSession,
        on_delete=models.CASCADE,
        related_name="messages",
        verbose_name="Диалог",
    )
    role = models.CharField("Роль", max_length=20, choices=ROLES)
    content = models.TextField("Сообщение")
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)

    class Meta:
        verbose_name = "Сообщение ИИ-чата"
        verbose_name_plural = "Сообщения ИИ-чата"
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.get_role_display()}: {self.content[:60]}"
