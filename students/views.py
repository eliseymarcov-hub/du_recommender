from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import AssistantQuestionForm, GradeForm
from .models import AiChatMessage, AiChatSession, EducationalMaterial, Grade, Notification, Recommendation, StudentProfile, Subject, Topic
from .services import ask_ai_assistant, build_recommendations_for_student


def _get_student_profile(user):
    return get_object_or_404(StudentProfile, user=user)


def _get_student_profile_or_none(user):
    return StudentProfile.objects.filter(user=user).first()


def _is_teacher(user):
    return user.is_staff or user.groups.filter(name="Преподаватель").exists()


def _require_teacher(request):
    if not _is_teacher(request.user):
        messages.error(request, "Доступ разрешен только преподавателю.")
        return redirect("dashboard")
    return None


@login_required
def dashboard(request):
    student = _get_student_profile_or_none(request.user)
    if student is None and _is_teacher(request.user):
        students = StudentProfile.objects.select_related("user").order_by("full_name")
        return render(
            request,
            "students/teacher_dashboard.html",
            {
                "students": students,
                "subjects_count": Subject.objects.count(),
                "grades_count": Grade.objects.count(),
                "active_recommendations_count": Recommendation.objects.filter(is_completed=False).count(),
                "latest_grades": Grade.objects.select_related("student", "subject", "topic").order_by("-date")[:10],
                "latest_recommendations": Recommendation.objects.select_related(
                    "student", "topic", "topic__subject"
                ).order_by("-created_at")[:10],
            },
        )

    if student is None:
        messages.error(request, "Для пользователя не найден профиль студента.")
        return redirect("login")

    build_recommendations_for_student(student)

    grades = (
        Grade.objects.filter(student=student)
        .select_related("subject", "topic")
        .order_by("-date")[:8]
    )
    subjects = Subject.objects.filter(grades__student=student).distinct().order_by("name")
    avg_grade = Grade.objects.filter(student=student).aggregate(avg=Avg("value"))["avg"]
    problem_topics_count = (
        Grade.objects.filter(student=student, value__lte=3)
        .values("topic")
        .distinct()
        .count()
    )
    notifications = Notification.objects.filter(student=student).order_by("is_read", "-created_at")[:5]
    recommendations = (
        Recommendation.objects.filter(student=student, is_completed=False)
        .select_related("topic", "topic__subject")
        .order_by("priority", "-created_at")[:5]
    )

    return render(
        request,
        "students/dashboard.html",
        {
            "student": student,
            "subjects": subjects,
            "grades": grades,
            "avg_grade": avg_grade,
            "problem_topics_count": problem_topics_count,
            "notifications": notifications,
            "recommendations": recommendations,
        },
    )


@login_required
def grades(request):
    student = _get_student_profile_or_none(request.user)
    student_id = request.GET.get("student")
    subject_id = request.GET.get("subject")
    if student is None and _is_teacher(request.user):
        grades_qs = Grade.objects.select_related("student", "subject", "topic")
        if student_id:
            grades_qs = grades_qs.filter(student_id=student_id)
        if subject_id:
            grades_qs = grades_qs.filter(subject_id=subject_id)
    else:
        student = _get_student_profile(request.user)
        grades_qs = Grade.objects.filter(student=student).select_related("subject", "topic")

    subject_stats = (
        grades_qs.values("subject__name")
        .annotate(avg=Avg("value"), total=Count("id"))
        .order_by("subject__name")
    )
    return render(
        request,
        "students/grades.html",
        {
            "student": student,
            "grades": grades_qs,
            "subject_stats": subject_stats,
            "students": StudentProfile.objects.order_by("full_name") if student is None else None,
            "subjects": Subject.objects.order_by("name") if student is None else None,
            "selected_student_id": int(student_id) if student is None and student_id and student_id.isdigit() else None,
            "selected_subject_id": int(subject_id) if student is None and subject_id and subject_id.isdigit() else None,
        },
    )


@login_required
def recommendations(request):
    student = _get_student_profile_or_none(request.user)
    if student is None and _is_teacher(request.user):
        recommendations_qs = (
            Recommendation.objects.select_related("student", "topic", "topic__subject")
            .prefetch_related("topic__materials")
            .order_by("is_completed", "-created_at")
        )
        return render(
            request,
            "students/recommendations.html",
            {
                "student": None,
                "recommendations": recommendations_qs,
                "is_teacher_view": True,
            },
        )

    student = _get_student_profile(request.user)
    build_recommendations_for_student(student)
    recommendations_qs = (
        Recommendation.objects.filter(student=student)
        .select_related("topic", "topic__subject")
        .prefetch_related("topic__materials")
    )
    return render(
        request,
        "students/recommendations.html",
        {
            "student": student,
            "recommendations": recommendations_qs,
        },
    )


@login_required
@require_POST
def complete_recommendation(request, pk):
    student = _get_student_profile(request.user)
    recommendation = get_object_or_404(Recommendation, pk=pk, student=student)
    recommendation.is_completed = True
    recommendation.save(update_fields=["is_completed"])
    messages.success(request, "Рекомендация отмечена как выполненная.")
    return redirect("recommendations")


@login_required
def materials(request):
    materials_qs = EducationalMaterial.objects.filter(is_verified=True).select_related("topic", "topic__subject")
    topics = Topic.objects.select_related("subject").order_by("subject__name", "name")
    topic_id = request.GET.get("topic")
    if topic_id:
        materials_qs = materials_qs.filter(topic_id=topic_id)
    return render(
        request,
        "students/materials.html",
        {
            "materials": materials_qs,
            "topics": topics,
            "selected_topic_id": int(topic_id) if topic_id and topic_id.isdigit() else None,
        },
    )


@login_required
def notifications(request):
    student = _get_student_profile_or_none(request.user)
    if student is None and _is_teacher(request.user):
        notifications_qs = Notification.objects.select_related("student")
        return render(
            request,
            "students/notifications.html",
            {
                "student": None,
                "notifications": notifications_qs,
                "is_teacher_view": True,
            },
        )

    student = _get_student_profile(request.user)
    notifications_qs = Notification.objects.filter(student=student)
    notifications_qs.filter(is_read=False).update(is_read=True)
    return render(
        request,
        "students/notifications.html",
        {
            "student": student,
            "notifications": notifications_qs,
        },
    )


@login_required
def teacher_grade_create(request):
    teacher_redirect = _require_teacher(request)
    if teacher_redirect:
        return teacher_redirect

    if request.method == "POST":
        form = GradeForm(request.POST)
        if form.is_valid():
            grade = form.save(commit=False)
            grade.teacher = request.user
            grade.save()
            _after_teacher_grade_save(grade, created=True)
            messages.success(request, "Оценка добавлена, студент получил уведомление.")
            return redirect("grades")
    else:
        form = GradeForm(initial={"date": timezone.localdate()})

    return render(
        request,
        "students/teacher_grade_form.html",
        {
            "form": form,
            "title": "Добавить оценку",
            "submit_label": "Добавить",
        },
    )


@login_required
def teacher_grade_edit(request, pk):
    teacher_redirect = _require_teacher(request)
    if teacher_redirect:
        return teacher_redirect

    grade = get_object_or_404(Grade.objects.select_related("student", "subject", "topic"), pk=pk)
    if request.method == "POST":
        form = GradeForm(request.POST, instance=grade)
        if form.is_valid():
            grade = form.save(commit=False)
            grade.teacher = grade.teacher or request.user
            grade.save()
            _after_teacher_grade_save(grade, created=False)
            messages.success(request, "Оценка обновлена.")
            return redirect("grades")
    else:
        form = GradeForm(instance=grade)

    return render(
        request,
        "students/teacher_grade_form.html",
        {
            "form": form,
            "title": "Редактировать оценку",
            "submit_label": "Сохранить",
        },
    )


@login_required
def assistant(request):
    student = _get_student_profile_or_none(request.user)
    if student is None:
        messages.error(request, "ИИ-ассистент доступен только студентам.")
        return redirect("dashboard")

    build_recommendations_for_student(student)
    session = (
        AiChatSession.objects.filter(student=student)
        .select_related("topic", "topic__subject")
        .order_by("-updated_at")
        .first()
    )
    if session is None:
        first_recommendation = (
            Recommendation.objects.filter(student=student, is_completed=False)
            .select_related("topic")
            .order_by("priority", "-created_at")
            .first()
        )
        session = AiChatSession.objects.create(
            student=student,
            topic=first_recommendation.topic if first_recommendation else None,
            title="Учебный ассистент",
        )

    if request.method == "POST":
        if request.POST.get("action") == "clear_history":
            session.messages.all().delete()
            session.openai_previous_response_id = ""
            session.save(update_fields=["openai_previous_response_id", "updated_at"])
            messages.success(request, "История ИИ-ассистента очищена.")
            return redirect(reverse("assistant"))

        form = AssistantQuestionForm(request.POST, student=student)
        if form.is_valid():
            topic = form.cleaned_data["topic"]
            question = form.cleaned_data["question"]
            if topic:
                session.topic = topic
            if not session.title:
                session.title = question[:120]
            session.save()
            user_message = AiChatMessage.objects.create(session=session, role=AiChatMessage.USER, content=question)
            answer, response_id = ask_ai_assistant(session, question)
            if _is_ai_service_error(answer):
                user_message.delete()
                messages.error(request, answer)
                return redirect(reverse("assistant"))
            AiChatMessage.objects.create(session=session, role=AiChatMessage.ASSISTANT, content=answer)
            if response_id:
                session.openai_previous_response_id = response_id
                session.save(update_fields=["openai_previous_response_id", "updated_at"])
            return redirect(reverse("assistant"))
    else:
        form = AssistantQuestionForm(student=student)

    return render(
        request,
        "students/assistant.html",
        {
            "student": student,
            "session": session,
            "messages_list": session.messages.all(),
            "form": form,
        },
    )


def _after_teacher_grade_save(grade, created):
    action = "выставлена" if created else "обновлена"
    Notification.objects.create(
        student=grade.student,
        text=(
            f"Вам {action} оценка {grade.value} по теме "
            f"«{grade.topic.name}» ({grade.get_assessment_type_display()})."
        ),
    )
    build_recommendations_for_student(grade.student)


def _is_ai_service_error(answer):
    return answer.startswith("ИИ-ассистент пока не настроен") or answer.startswith("Не удалось получить ответ")
