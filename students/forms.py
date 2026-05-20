from django import forms
from django.utils import timezone

from .models import AiChatSession, Grade, Topic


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
        super().__init__(*args, **kwargs)
        self.fields["date"].initial = self.fields["date"].initial or timezone.localdate()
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
