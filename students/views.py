from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import (
    AssistantQuestionForm,
    AssignmentForm,
    AssignmentGradeForm,
    AssignmentSubmissionForm,
    DirectMessageForm,
    GradeForm,
    StudentRegistrationForm,
    TeacherRegistrationForm,
)
from .models import (
    AiChatMessage,
    AiChatSession,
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
from .services import ask_ai_assistant, build_recommendations_for_student, materials_for_recommendation


def _get_student_profile(user):
    return get_object_or_404(StudentProfile, user=user)


def _get_student_profile_or_none(user):
    return StudentProfile.objects.filter(user=user).first()


def _is_teacher(user):
    if user.is_staff:
        return True
    profile = TeacherProfile.objects.filter(user=user).first()
    return profile is not None and profile.is_approved


def _require_teacher(request):
    if not _is_teacher(request.user):
        if TeacherProfile.objects.filter(user=request.user, is_approved=False).exists():
            messages.info(request, "Заявка преподавателя ожидает подтверждения администратора.")
            return redirect("teacher_pending")
        messages.error(request, "Доступ разрешен только преподавателю.")
        return redirect("dashboard")
    return None


def _require_approved_student(request):
    student = _get_student_profile(request.user)
    if not student.is_approved:
        messages.info(request, "Заявка студента ожидает подтверждения администратора.")
        return None, redirect("student_pending")
    return student, None


def register_choice(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "students/register_choice.html")


def register_student(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST":
        form = StudentRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.email = form.cleaned_data["email"]
            user.first_name = form.cleaned_data["full_name"].split(" ", 1)[0]
            user.save()
            group, _ = Group.objects.get_or_create(name="Студент")
            user.groups.add(group)
            StudentProfile.objects.create(
                user=user,
                full_name=form.cleaned_data["full_name"],
                group=form.cleaned_data["group"],
                is_approved=False,
            )
            login(request, user)
            messages.info(request, "Заявка студента отправлена. Дождитесь подтверждения администратора.")
            return redirect("student_pending")
    else:
        form = StudentRegistrationForm()
    return render(request, "students/register_form.html", {"form": form, "title": "Регистрация студента"})


def register_teacher(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST":
        form = TeacherRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.email = form.cleaned_data["email"]
            user.first_name = form.cleaned_data["full_name"].split(" ", 1)[0]
            user.save()
            group, _ = Group.objects.get_or_create(name="Преподаватель")
            user.groups.add(group)
            profile = TeacherProfile.objects.create(
                user=user,
                full_name=form.cleaned_data["full_name"],
                is_approved=False,
            )
            profile.subjects.set(form.cleaned_data["subjects"])
            login(request, user)
            messages.info(request, "Заявка преподавателя отправлена. Дождитесь подтверждения администратора.")
            return redirect("teacher_pending")
    else:
        form = TeacherRegistrationForm()
    return render(request, "students/register_form.html", {"form": form, "title": "Регистрация преподавателя"})


@login_required
def teacher_pending(request):
    profile = get_object_or_404(TeacherProfile, user=request.user)
    if profile.is_approved:
        return redirect("dashboard")
    return render(request, "students/teacher_pending.html", {"profile": profile})


@login_required
def student_pending(request):
    profile = get_object_or_404(StudentProfile, user=request.user)
    if profile.is_approved:
        return redirect("dashboard")
    return render(request, "students/student_pending.html", {"profile": profile})


@login_required
def dashboard(request):
    student = _get_student_profile_or_none(request.user)
    if student is not None and not student.is_approved:
        return redirect("student_pending")
    if student is None and TeacherProfile.objects.filter(user=request.user, is_approved=False).exists():
        return redirect("teacher_pending")
    if student is None and _is_teacher(request.user):
        teacher_subjects = _teacher_subjects(request.user)
        latest_grades = Grade.objects.select_related("student", "subject", "topic").order_by("-date")
        if teacher_subjects is not None:
            latest_grades = latest_grades.filter(subject__in=teacher_subjects)
        students = StudentProfile.objects.select_related("user").order_by("full_name")
        return render(
            request,
            "students/teacher_dashboard.html",
            {
                "students": students,
                "subjects_count": Subject.objects.count(),
                "grades_count": Grade.objects.count(),
                "teacher_subjects": teacher_subjects,
                "latest_grades": latest_grades[:10],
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
        teacher_subjects = _teacher_subjects(request.user)
        grades_qs = Grade.objects.select_related("student", "subject", "topic")
        if teacher_subjects is not None:
            grades_qs = grades_qs.filter(subject__in=teacher_subjects)
        if student_id:
            grades_qs = grades_qs.filter(student_id=student_id)
        if subject_id:
            grades_qs = grades_qs.filter(subject_id=subject_id)
    else:
        student, student_redirect = _require_approved_student(request)
        if student_redirect:
            return student_redirect
        grades_qs = Grade.objects.filter(student=student).select_related("subject", "topic")
        Notification.objects.filter(student=student, is_read=False, text__icontains="оцен").update(is_read=True)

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
            "subjects": _teacher_subjects(request.user) if student is None else None,
            "selected_student_id": int(student_id) if student is None and student_id and student_id.isdigit() else None,
            "selected_subject_id": int(subject_id) if student is None and subject_id and subject_id.isdigit() else None,
        },
    )


@login_required
def recommendations(request):
    student = _get_student_profile_or_none(request.user)
    if student is None and _is_teacher(request.user):
        messages.error(request, "Рекомендации доступны только студентам.")
        return redirect("dashboard")

    student, student_redirect = _require_approved_student(request)
    if student_redirect:
        return student_redirect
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
            "recommendations": _recommendations_with_materials(recommendations_qs),
        },
    )


@login_required
@require_POST
def complete_recommendation(request, pk):
    student, student_redirect = _require_approved_student(request)
    if student_redirect:
        return student_redirect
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
def chat_contacts(request):
    student = _get_student_profile_or_none(request.user)
    if student is not None:
        if not student.is_approved:
            messages.info(request, "Заявка студента ожидает подтверждения администратора.")
            return redirect("student_pending")
        teachers = TeacherProfile.objects.prefetch_related("subjects").order_by("full_name")
        return render(request, "students/chat_contacts.html", {"student": student, "teachers": teachers})

    teacher_redirect = _require_teacher(request)
    if teacher_redirect:
        return teacher_redirect

    students = StudentProfile.objects.select_related("user").order_by("full_name")
    return render(request, "students/chat_contacts.html", {"students": students, "teacher": request.user.teacher_profile})


@login_required
def chat_with_teacher(request, teacher_id):
    student, student_redirect = _require_approved_student(request)
    if student_redirect:
        return student_redirect
    teacher = get_object_or_404(TeacherProfile.objects.prefetch_related("subjects"), pk=teacher_id)
    return _chat_room(request, student=student, teacher=teacher)


@login_required
def chat_with_student(request, student_id):
    teacher_redirect = _require_teacher(request)
    if teacher_redirect:
        return teacher_redirect

    teacher = get_object_or_404(TeacherProfile, user=request.user)
    student = get_object_or_404(StudentProfile, pk=student_id)
    return _chat_room(request, student=student, teacher=teacher)


def _chat_room(request, student, teacher):
    if request.method == "POST":
        form = DirectMessageForm(request.POST, request.FILES)
        if form.is_valid():
            message = form.save(commit=False)
            message.student = student
            message.teacher = teacher
            message.sender = request.user
            message.save()
            if request.user == teacher.user:
                Notification.objects.create(
                    student=student,
                    text=f"Новое сообщение от преподавателя {teacher.full_name}.",
                )
            else:
                Notification.objects.create(
                    recipient=teacher.user,
                    text=f"Новое сообщение от студента {student.full_name}.",
                )
            return redirect(_chat_redirect_name(request.user, student, teacher))
    else:
        form = DirectMessageForm()

    messages_qs = DirectMessage.objects.filter(student=student, teacher=teacher).select_related("sender")
    messages_qs.exclude(sender=request.user).update(is_read=True)
    return render(
        request,
        "students/chat_room.html",
        {
            "student": student,
            "teacher": teacher,
            "chat_messages": messages_qs,
            "form": form,
        },
    )


def _chat_redirect_name(user, student, teacher):
    if user == student.user:
        return reverse("chat_with_teacher", kwargs={"teacher_id": teacher.id})
    return reverse("chat_with_student", kwargs={"student_id": student.id})


@login_required
def assignments(request):
    student = _get_student_profile_or_none(request.user)
    if student is not None:
        if not student.is_approved:
            messages.info(request, "Заявка студента ожидает подтверждения администратора.")
            return redirect("student_pending")
        assignments_qs = (
            Assignment.objects.filter(student=student)
            .select_related("teacher", "subject", "topic", "grade")
            .order_by("status", "-created_at")
        )
        return render(request, "students/assignments.html", {"assignments": assignments_qs, "student": student})

    teacher_redirect = _require_teacher(request)
    if teacher_redirect:
        return teacher_redirect

    teacher = get_object_or_404(TeacherProfile, user=request.user)
    assignments_qs = (
        Assignment.objects.filter(teacher=teacher)
        .select_related("student", "subject", "topic", "grade")
        .order_by("status", "-created_at")
    )
    return render(request, "students/assignments.html", {"assignments": assignments_qs, "teacher": teacher})


@login_required
def assignment_create(request):
    teacher_redirect = _require_teacher(request)
    if teacher_redirect:
        return teacher_redirect

    teacher = get_object_or_404(TeacherProfile, user=request.user)
    if request.method == "POST":
        form = AssignmentForm(request.POST, request.FILES, teacher=request.user)
        if form.is_valid():
            assignment = form.save(commit=False)
            assignment.teacher = teacher
            assignment.status = Assignment.ASSIGNED
            assignment.save()
            Notification.objects.create(
                student=assignment.student,
                text=f"Новое домашнее задание по теме «{assignment.topic.name}»: {assignment.title}.",
            )
            messages.success(request, "Задание назначено, студент получил уведомление.")
            return redirect("assignments")
    else:
        form = AssignmentForm(teacher=request.user)

    return render(
        request,
        "students/assignment_form.html",
        {"form": form, "title": "Назначить домашнее задание", "submit_label": "Назначить"},
    )


@login_required
def assignment_submit(request, pk):
    student, student_redirect = _require_approved_student(request)
    if student_redirect:
        return student_redirect
    assignment = get_object_or_404(Assignment.objects.select_related("student", "teacher", "subject", "topic"), pk=pk, student=student)
    if assignment.status == Assignment.GRADED:
        messages.error(request, "Это задание уже оценено.")
        return redirect("assignments")

    if request.method == "POST":
        form = AssignmentSubmissionForm(request.POST, request.FILES, instance=assignment)
        if form.is_valid():
            assignment = form.save(commit=False)
            assignment.status = Assignment.SUBMITTED
            assignment.submitted_at = timezone.now()
            assignment.save()
            messages.success(request, "Задание отправлено преподавателю.")
            return redirect("assignments")
    else:
        form = AssignmentSubmissionForm(instance=assignment)

    return render(request, "students/assignment_submit.html", {"assignment": assignment, "form": form})


@login_required
def assignment_grade(request, pk):
    teacher_redirect = _require_teacher(request)
    if teacher_redirect:
        return teacher_redirect

    teacher = get_object_or_404(TeacherProfile, user=request.user)
    assignment = get_object_or_404(
        Assignment.objects.select_related("student", "teacher", "subject", "topic"),
        pk=pk,
        teacher=teacher,
    )
    if not assignment.student_file:
        messages.error(request, "Студент еще не прикрепил выполненное задание.")
        return redirect("assignments")

    if request.method == "POST":
        form = AssignmentGradeForm(request.POST)
        if form.is_valid():
            grade = Grade.objects.create(
                student=assignment.student,
                subject=assignment.subject,
                topic=assignment.topic,
                value=form.cleaned_data["value"],
                assessment_type=Grade.HOMEWORK,
                reason=form.cleaned_data["reason"] or assignment.title,
                comment=form.cleaned_data["comment"],
                teacher=request.user,
                date=timezone.localdate(),
            )
            assignment.grade = grade
            assignment.status = Assignment.GRADED
            assignment.save(update_fields=["grade", "status", "updated_at"])
            _after_teacher_grade_save(grade, created=True)
            messages.success(request, "Работа оценена, оценка добавлена в журнал.")
            return redirect("assignments")
    else:
        form = AssignmentGradeForm(initial={"reason": assignment.title})

    return render(request, "students/assignment_grade.html", {"assignment": assignment, "form": form})


@login_required
def notifications(request):
    student = _get_student_profile_or_none(request.user)
    if student is None and _is_teacher(request.user):
        notifications_qs = Notification.objects.filter(recipient=request.user)
        notifications_qs.filter(is_read=False).update(is_read=True)
        return render(
            request,
            "students/notifications.html",
            {
                "student": None,
                "notifications": notifications_qs,
                "is_teacher_view": True,
            },
        )

    student, student_redirect = _require_approved_student(request)
    if student_redirect:
        return student_redirect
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
        form = GradeForm(request.POST, teacher=request.user)
        if form.is_valid():
            grade = form.save(commit=False)
            grade.teacher = request.user
            grade.save()
            _after_teacher_grade_save(grade, created=True)
            messages.success(request, "Оценка добавлена, студент получил уведомление.")
            return redirect("grades")
    else:
        form = GradeForm(initial={"date": timezone.localdate()}, teacher=request.user)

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
    teacher_subjects = _teacher_subjects(request.user)
    if teacher_subjects is not None and not teacher_subjects.filter(id=grade.subject_id).exists():
        messages.error(request, "Вы не можете редактировать оценку по чужой дисциплине.")
        return redirect("grades")
    if request.method == "POST":
        form = GradeForm(request.POST, instance=grade, teacher=request.user)
        if form.is_valid():
            grade = form.save(commit=False)
            grade.teacher = grade.teacher or request.user
            grade.save()
            _after_teacher_grade_save(grade, created=False)
            messages.success(request, "Оценка обновлена.")
            return redirect("grades")
    else:
        form = GradeForm(instance=grade, teacher=request.user)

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
    if not student.is_approved:
        messages.info(request, "Заявка студента ожидает подтверждения администратора.")
        return redirect("student_pending")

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


def _recommendations_with_materials(recommendations_qs):
    return [
        {
            "recommendation": recommendation,
            "materials": materials_for_recommendation(recommendation),
        }
        for recommendation in recommendations_qs
    ]


def _teacher_subjects(user):
    profile = TeacherProfile.objects.filter(user=user).first()
    if profile is None:
        return None
    return profile.subjects.order_by("name")
