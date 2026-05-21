from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils import timezone

from .models import AiChatSession, Assignment, DirectMessage, Grade, Subject, Topic


class BaseRegistrationForm(UserCreationForm):
    email = forms.EmailField(label="Email", required=False)
    full_name = forms.CharField(label="ФИО", max_length=150)

    class Meta:
        model = User
        fields = ["username", "email", "full_name", "password1", "password2"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxSelectMultiple):
                continue
            field.widget.attrs["class"] = "form-control"


class StudentRegistrationForm(BaseRegistrationForm):
    group = forms.CharField(label="Группа", max_length=50)

    class Meta(BaseRegistrationForm.Meta):
        fields = ["username", "email", "full_name", "group", "password1", "password2"]


class TeacherRegistrationForm(BaseRegistrationForm):
    subjects = forms.ModelMultipleChoiceField(
        label="Дисциплины",
        queryset=Subject.objects.order_by("name"),
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta(BaseRegistrationForm.Meta):
        fields = ["username", "email", "full_name", "subjects", "password1", "password2"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)


class GradeForm(forms.ModelForm):
    class Meta:
        model = Grade
        fields = [
            "student",
            "subject",
            "topic",
            "value",
            "assessment_type",
            "reason",
            "date",
            "comment",
        ]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "reason": forms.Textarea(attrs={"rows": 3}),
            "comment": forms.TextInput(),
        }

    def __init__(self, *args, **kwargs):
        teacher = kwargs.pop("teacher", None)
        super().__init__(*args, **kwargs)
        self.teacher = teacher
        self.fields["date"].initial = self.fields["date"].initial or timezone.localdate()
        if teacher is not None and hasattr(teacher, "teacher_profile"):
            allowed_subjects = teacher.teacher_profile.subjects.all()
            self.fields["subject"].queryset = allowed_subjects
            self.fields["topic"].queryset = Topic.objects.filter(subject__in=allowed_subjects).select_related("subject")
        for field in self.fields.values():
            css_class = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs["class"] = css_class

    def clean_value(self):
        value = self.cleaned_data["value"]
        if value < 2 or value > 5:
            raise forms.ValidationError("Оценка должна быть от 2 до 5.")
        return value

    def clean(self):
        cleaned_data = super().clean()
        subject = cleaned_data.get("subject")
        topic = cleaned_data.get("topic")
        if subject and topic and topic.subject_id != subject.id:
            raise forms.ValidationError("Выбранная тема не относится к указанной дисциплине.")
        if subject and self.teacher is not None and hasattr(self.teacher, "teacher_profile"):
            is_allowed = self.teacher.teacher_profile.subjects.filter(id=subject.id).exists()
            if not is_allowed:
                raise forms.ValidationError("Вы не можете ставить оценки по этой дисциплине.")
        return cleaned_data


class AssistantQuestionForm(forms.Form):
    topic = forms.ModelChoiceField(
        queryset=Topic.objects.select_related("subject"),
        required=False,
        label="Тема",
        empty_label="Автоматически по моим рекомендациям",
    )
    question = forms.CharField(
        label="Вопрос",
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Например: объясни логарифмы простыми словами"}),
        max_length=2000,
    )

    def __init__(self, *args, **kwargs):
        student = kwargs.pop("student", None)
        super().__init__(*args, **kwargs)
        if student is not None:
            topic_ids = student.recommendations.filter(is_completed=False).values_list("topic_id", flat=True)
            if topic_ids:
                self.fields["topic"].queryset = Topic.objects.filter(id__in=topic_ids).select_related("subject")
        for field in self.fields.values():
            css_class = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs["class"] = css_class


class AssistantSessionForm(forms.ModelForm):
    class Meta:
        model = AiChatSession
        fields = ["topic"]


class DirectMessageForm(forms.ModelForm):
    class Meta:
        model = DirectMessage
        fields = ["text", "attachment"]
        widgets = {
            "text": forms.Textarea(attrs={"rows": 3, "placeholder": "Напишите сообщение"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["text"].widget.attrs["class"] = "form-control"
        self.fields["attachment"].widget.attrs["class"] = "form-control"


class AssignmentForm(forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ["student", "subject", "topic", "title", "description", "due_date", "teacher_file"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "due_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        teacher = kwargs.pop("teacher", None)
        super().__init__(*args, **kwargs)
        self.teacher = teacher
        if teacher is not None and hasattr(teacher, "teacher_profile"):
            allowed_subjects = teacher.teacher_profile.subjects.all()
            self.fields["subject"].queryset = allowed_subjects
            self.fields["topic"].queryset = Topic.objects.filter(subject__in=allowed_subjects).select_related("subject")
        for field in self.fields.values():
            css_class = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs["class"] = css_class

    def clean(self):
        cleaned_data = super().clean()
        subject = cleaned_data.get("subject")
        topic = cleaned_data.get("topic")
        if subject and topic and topic.subject_id != subject.id:
            raise forms.ValidationError("Выбранная тема не относится к указанной дисциплине.")
        if subject and self.teacher is not None and hasattr(self.teacher, "teacher_profile"):
            is_allowed = self.teacher.teacher_profile.subjects.filter(id=subject.id).exists()
            if not is_allowed:
                raise forms.ValidationError("Вы не можете назначать задания по этой дисциплине.")
        return cleaned_data


class AssignmentSubmissionForm(forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ["student_file", "student_comment"]
        widgets = {
            "student_comment": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student_file"].required = True
        self.fields["student_file"].widget.attrs["class"] = "form-control"
        self.fields["student_comment"].widget.attrs["class"] = "form-control"


class AssignmentGradeForm(forms.Form):
    value = forms.IntegerField(label="Оценка", min_value=2, max_value=5)
    reason = forms.CharField(
        label="За что поставлена оценка",
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
    )
    comment = forms.CharField(label="Комментарий", max_length=255, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
