from .models import Assignment, DirectMessage, Notification, StudentProfile, TeacherProfile


def nav_badges(request):
    user = request.user
    if not user.is_authenticated:
        return {"nav_badges": {}, "nav_user_role": None, "nav_can_use_app": False}

    student = StudentProfile.objects.filter(user=user).first()
    if student is not None:
        if not student.is_approved:
            return {"nav_badges": {}, "nav_user_role": "student", "nav_can_use_app": False}
        unread_notifications = Notification.objects.filter(student=student, is_read=False).count()
        unread_messages = DirectMessage.objects.filter(student=student, is_read=False).exclude(sender=user).count()
        active_assignments = Assignment.objects.filter(student=student, status=Assignment.ASSIGNED).count()
        grade_notifications = Notification.objects.filter(
            student=student,
            is_read=False,
            text__icontains="оцен",
        ).count()
        return {
            "nav_badges": {
                "dashboard": 0,
                "grades": grade_notifications,
                "assignments": active_assignments,
                "chat": unread_messages,
            },
            "nav_user_role": "student",
            "nav_can_use_app": True,
        }

    teacher = TeacherProfile.objects.filter(user=user).first()
    if teacher is not None:
        if not teacher.is_approved:
            return {"nav_badges": {}, "nav_user_role": "teacher", "nav_can_use_app": False}
        unread_notifications = Notification.objects.filter(recipient=user, is_read=False).count()
        unread_messages = DirectMessage.objects.filter(teacher=teacher, is_read=False).exclude(sender=user).count()
        submitted_assignments = Assignment.objects.filter(teacher=teacher, status=Assignment.SUBMITTED).count()
        return {
            "nav_badges": {
                "dashboard": 0,
                "grades": 0,
                "assignments": submitted_assignments,
                "chat": unread_messages,
            },
            "nav_user_role": "teacher",
            "nav_can_use_app": True,
        }

    return {"nav_badges": {}, "nav_user_role": None, "nav_can_use_app": True}
