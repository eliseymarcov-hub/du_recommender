from django.contrib import admin

from .models import (
    EducationalMaterial,
    Grade,
    AiChatMessage,
    AiChatSession,
    Assignment,
    DirectMessage,
    Notification,
    Recommendation,
    StudentProfile,
    Subject,
    TeacherProfile,
    Topic,
)


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "group", "user", "is_approved")
    list_filter = ("is_approved", "group")
    search_fields = ("full_name", "group", "user__username")
    ordering = ("is_approved", "full_name")
    actions = ("approve_students",)

    @admin.action(description="Подтвердить выбранных студентов")
    def approve_students(self, request, queryset):
        updated = queryset.update(is_approved=True)
        self.message_user(request, f"Подтверждено студентов: {updated}.")


@admin.register(TeacherProfile)
class TeacherProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "user", "is_approved", "subjects_list")
    list_filter = ("is_approved", "subjects")
    search_fields = ("full_name", "user__username", "subjects__name")
    autocomplete_fields = ("user",)
    filter_horizontal = ("subjects",)
    ordering = ("is_approved", "full_name")
    actions = ("approve_teachers",)

    def subjects_list(self, obj):
        return ", ".join(obj.subjects.values_list("name", flat=True))

    @admin.action(description="Подтвердить выбранных преподавателей")
    def approve_teachers(self, request, queryset):
        updated = queryset.update(is_approved=True)
        self.message_user(request, f"Подтверждено преподавателей: {updated}.")


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ("name", "subject")
    list_filter = ("subject",)
    search_fields = ("name", "subject__name")


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ("student", "subject", "topic", "value", "assessment_type", "date", "teacher")
    list_filter = ("subject", "topic", "value", "assessment_type", "date")
    search_fields = ("student__full_name", "subject__name", "topic__name", "reason", "comment")
    autocomplete_fields = ("student", "subject", "topic", "teacher")


@admin.register(DirectMessage)
class DirectMessageAdmin(admin.ModelAdmin):
    list_display = ("student", "teacher", "sender", "created_at", "is_read")
    list_filter = ("teacher", "created_at", "is_read")
    search_fields = ("student__full_name", "teacher__full_name", "sender__username", "text")
    autocomplete_fields = ("student", "teacher", "sender")


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ("title", "student", "teacher", "subject", "topic", "status", "due_date")
    list_filter = ("status", "subject", "teacher", "due_date")
    search_fields = ("title", "description", "student__full_name", "teacher__full_name")
    autocomplete_fields = ("student", "teacher", "subject", "topic", "grade")


@admin.register(EducationalMaterial)
class EducationalMaterialAdmin(admin.ModelAdmin):
    list_display = ("title", "topic", "material_type", "is_verified", "status_code", "link")
    list_filter = ("material_type", "topic__subject", "is_verified")
    search_fields = ("title", "description", "topic__name")
    autocomplete_fields = ("topic",)


@admin.register(Recommendation)
class RecommendationAdmin(admin.ModelAdmin):
    list_display = ("student", "topic", "priority", "is_completed", "created_at")
    list_filter = ("priority", "is_completed", "created_at")
    search_fields = ("student__full_name", "topic__name", "text")
    autocomplete_fields = ("student", "topic")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("student", "text", "is_read", "created_at")
    list_filter = ("is_read", "created_at")
    search_fields = ("student__full_name", "text")
    autocomplete_fields = ("student",)


class AiChatMessageInline(admin.TabularInline):
    model = AiChatMessage
    extra = 0
    readonly_fields = ("role", "content", "created_at")
    can_delete = False


@admin.register(AiChatSession)
class AiChatSessionAdmin(admin.ModelAdmin):
    list_display = ("student", "topic", "title", "updated_at")
    list_filter = ("topic__subject", "created_at")
    search_fields = ("student__full_name", "title", "topic__name")
    autocomplete_fields = ("student", "topic")
    inlines = (AiChatMessageInline,)


@admin.register(AiChatMessage)
class AiChatMessageAdmin(admin.ModelAdmin):
    list_display = ("session", "role", "created_at")
    list_filter = ("role", "created_at")
    search_fields = ("content", "session__student__full_name")
