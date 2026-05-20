import json
import re
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.db.models import Min

from .models import AiChatSession, EducationalMaterial, Grade, Notification, Recommendation, StudentProfile


FALLBACK_MATERIALS_BY_SUBJECT = {
    "Математика": [
        {
            "title": "Справочник по математике: теория и примеры",
            "description": "Русскоязычный справочник с базовой теорией, формулами и примерами решений.",
            "link": "https://ru.onlinemschool.com/math/",
            "material_type": EducationalMaterial.ARTICLE,
        },
        {
            "title": "Решу ЕГЭ: математика",
            "description": "Банк тренировочных заданий по школьной математике с проверкой ответов.",
            "link": "https://mathb-ege.sdamgia.ru/",
            "material_type": EducationalMaterial.PRACTICE,
        },
        {
            "title": "Вся элементарная математика",
            "description": "Разделы по алгебре, функциям и типовым преобразованиям с объяснениями.",
            "link": "https://www.math10.com/ru/",
            "material_type": EducationalMaterial.BOOK,
        },
    ],
    "Информатика": [
        {
            "title": "SQL Academy: интерактивный тренажер SQL",
            "description": "Практика SQL-запросов в браузере с заданиями и проверкой.",
            "link": "https://sql-academy.org/ru/trainer",
            "material_type": EducationalMaterial.PRACTICE,
        },
        {
            "title": "Учебник SQL на русском",
            "description": "Последовательное объяснение SELECT, WHERE, JOIN и других конструкций SQL.",
            "link": "https://sql-tutorial.ru/ru/book/",
            "material_type": EducationalMaterial.BOOK,
        },
        {
            "title": "Stepik: каталог курсов по программированию",
            "description": "Русскоязычные курсы по SQL, алгоритмам и основам программирования.",
            "link": "https://stepik.org/catalog/search?free=true&q=SQL",
            "material_type": EducationalMaterial.VIDEO,
        },
    ],
    "Физика": [
        {
            "title": "Решу ЕГЭ: физика",
            "description": "Банк задач по физике с тематическими тренировками.",
            "link": "https://phys-ege.sdamgia.ru/",
            "material_type": EducationalMaterial.PRACTICE,
        },
        {
            "title": "AFPortal: задачи по кинематике с решениями",
            "description": "Подборка задач по кинематике с подробными решениями.",
            "link": "https://www.afportal.ru/physics/task/kinematics",
            "material_type": EducationalMaterial.TASKS,
        },
        {
            "title": "Физика: задачи и формулы",
            "description": "Русскоязычный сайт с формулами и задачами по основным разделам физики.",
            "link": "https://fizikazadachi.ru/",
            "material_type": EducationalMaterial.ARTICLE,
        },
    ],
}

THEORY_TYPES = {EducationalMaterial.BOOK, EducationalMaterial.ARTICLE}


def materials_for_recommendation(recommendation: Recommendation, minimum: int = 3) -> list[dict]:
    topic = recommendation.topic
    topic_materials = topic.materials.filter(is_verified=True).order_by("material_type", "title")
    materials = [_material_to_card(material) for material in topic_materials[:minimum]]

    if not _has_theory_material(materials):
        theory_material = topic_materials.filter(material_type__in=THEORY_TYPES).first()
        if theory_material is not None:
            materials = _prepend_unique(_material_to_card(theory_material), materials, minimum)
        else:
            fallback_theory = _first_fallback_theory(topic.subject.name)
            if fallback_theory is not None:
                materials = _prepend_unique(_fallback_to_card(fallback_theory), materials, minimum)

    if len(materials) >= minimum:
        return materials

    seen_links = {material["link"] for material in materials}
    for fallback in FALLBACK_MATERIALS_BY_SUBJECT.get(topic.subject.name, []):
        if fallback["link"] in seen_links:
            continue
        materials.append(_fallback_to_card(fallback))
        seen_links.add(fallback["link"])
        if len(materials) >= minimum:
            break

    return materials


def _material_to_card(material: EducationalMaterial) -> dict:
    return {
        "title": material.title,
        "description": material.description,
        "link": material.link,
        "type_display": material.get_material_type_display(),
        "is_fallback": False,
        "is_theory": material.material_type in THEORY_TYPES,
    }


def _fallback_to_card(fallback: dict) -> dict:
    return {
        "title": fallback["title"],
        "description": fallback["description"],
        "link": fallback["link"],
        "type_display": dict(EducationalMaterial.MATERIAL_TYPES).get(
            fallback["material_type"],
            "Материал",
        ),
        "is_fallback": True,
        "is_theory": fallback["material_type"] in THEORY_TYPES,
    }


def _has_theory_material(materials: list[dict]) -> bool:
    return any(material["is_theory"] for material in materials)


def _first_fallback_theory(subject_name: str) -> dict | None:
    return next(
        (
            fallback
            for fallback in FALLBACK_MATERIALS_BY_SUBJECT.get(subject_name, [])
            if fallback["material_type"] in THEORY_TYPES
        ),
        None,
    )


def _prepend_unique(material: dict, materials: list[dict], limit: int) -> list[dict]:
    if any(item["link"] == material["link"] for item in materials):
        return materials
    return [material, *materials][:limit]


def build_recommendations_for_student(student: StudentProfile) -> dict:
    """Create active recommendations for topics where the student has grades 2 or 3."""
    weak_topics = (
        Grade.objects.filter(student=student, value__lte=3)
        .values("topic")
        .annotate(lowest_grade=Min("value"))
    )

    created_recommendations = []
    created_notifications = []

    for weak_topic in weak_topics:
        topic_id = weak_topic["topic"]
        lowest_grade = weak_topic["lowest_grade"]
        priority = Recommendation.HIGH if lowest_grade <= 2 else Recommendation.MEDIUM

        exists_active = Recommendation.objects.filter(
            student=student,
            topic_id=topic_id,
            is_completed=False,
        ).exists()
        if exists_active:
            continue

        material_count = EducationalMaterial.objects.filter(topic_id=topic_id).count()
        recommendation = Recommendation.objects.create(
            student=student,
            topic_id=topic_id,
            priority=priority,
            text=(
                "Обнаружена низкая успеваемость по теме. "
                f"Изучите подобранные материалы и выполните практические задания. "
                f"Доступно материалов: {material_count}."
            ),
        )
        notification = Notification.objects.create(
            student=student,
            text=f"Сформирована новая рекомендация по теме «{recommendation.topic.name}».",
        )
        created_recommendations.append(recommendation)
        created_notifications.append(notification)

    return {
        "created_recommendations": created_recommendations,
        "created_notifications": created_notifications,
    }


def build_student_learning_context(student: StudentProfile, session: AiChatSession) -> str:
    grades = (
        Grade.objects.filter(student=student)
        .select_related("subject", "topic")
        .order_by("-date")[:12]
    )
    active_recommendations = (
        Recommendation.objects.filter(student=student, is_completed=False)
        .select_related("topic", "topic__subject")
        .order_by("priority", "-created_at")[:8]
    )

    topic = session.topic
    if topic is None and active_recommendations:
        topic = active_recommendations[0].topic

    materials = EducationalMaterial.objects.none()
    if topic is not None:
        materials = EducationalMaterial.objects.filter(topic=topic, is_verified=True)

    grade_lines = [
        f"- {grade.date:%d.%m.%Y}: {grade.subject.name}, {grade.topic.name}, "
        f"{grade.get_assessment_type_display()}, оценка {grade.value}. "
        f"Причина: {grade.reason or grade.comment or 'не указана'}"
        for grade in grades
    ]
    recommendation_lines = [
        f"- {rec.topic.subject.name}: {rec.topic.name}, приоритет {rec.get_priority_display()}"
        for rec in active_recommendations
    ]
    material_lines = [
        f"- {material.title} ({material.get_material_type_display()}): {material.link}"
        for material in materials
    ]

    return "\n".join(
        [
            f"Студент: {student.full_name}, группа {student.group}.",
            f"Выбранная тема: {topic.subject.name + ': ' + topic.name if topic else 'не выбрана'}.",
            "Последние оценки:",
            *(grade_lines or ["- оценок пока нет"]),
            "Активные рекомендации:",
            *(recommendation_lines or ["- активных рекомендаций нет"]),
            "Проверенные материалы по теме:",
            *(material_lines or ["- проверенных материалов по теме нет"]),
        ]
    )


def ask_ai_assistant(session: AiChatSession, question: str) -> tuple[str, str]:
    context = build_student_learning_context(session.student, session)
    instructions = (
        "Ты учебный ИИ-ассистент в личном кабинете студента. "
        "Всегда отвечай на русском языке, грамотно и без смешивания языков. "
        "Если студент просит объяснить тему, сразу объясняй ее, не задавай уточняющих вопросов без необходимости. "
        "Структура ответа: 1) короткое определение, 2) простая аналогия, 3) пример с решением, 4) типичная ошибка, 5) мини-задание для проверки. "
        "Не используй Markdown-разметку: не пиши ###, **, __, `, списки с # и другие служебные символы форматирования. "
        "Оформляй ответ обычным текстом с нумерованными пунктами и переносами строк. "
        "Объясняй пошагово, простыми словами, но математически корректно. "
        "Не решай контрольные работы полностью вместо студента: для задач показывай ход мысли и предлагай следующий шаг. "
        "Опирайся на переданный учебный контекст и проверенные материалы, но не пересказывай служебные данные студенту. "
        "Если проверенных материалов нет, честно скажи об этом и дай общее объяснение без выдуманных ссылок. "
        "Не раскрывай данные других студентов. Не пиши бессвязный текст; если ответ получается неуверенным, переформулируй проще."
    )
    prompt = f"{context}\n\nВопрос студента: {question}"

    try:
        if settings.AI_PROVIDER == "openrouter":
            if not settings.OPENROUTER_API_KEY:
                return (
                    "ИИ-ассистент пока не настроен: добавьте переменную OPENROUTER_API_KEY в файл .env и перезапустите сервер.",
                    "",
                )
            return _ask_openai_compatible_chat_completions(
                base_url=settings.OPENROUTER_BASE_URL,
                api_key=settings.OPENROUTER_API_KEY,
                models=_openrouter_models(),
                instructions=instructions,
                prompt=prompt,
                provider_name="OpenRouter",
                extra_headers={
                    "HTTP-Referer": settings.OPENROUTER_SITE_URL,
                    "X-Title": settings.OPENROUTER_APP_NAME,
                },
            )

        if settings.AI_PROVIDER == "groq":
            if not settings.GROQ_API_KEY:
                return (
                    "ИИ-ассистент пока не настроен: добавьте переменную GROQ_API_KEY в файл .env и перезапустите сервер.",
                    "",
                )
            return _ask_openai_compatible_chat_completions(
                base_url=settings.GROQ_BASE_URL,
                api_key=settings.GROQ_API_KEY,
                models=[settings.GROQ_MODEL],
                instructions=instructions,
                prompt=prompt,
                provider_name="Groq",
            )

        if settings.AI_PROVIDER == "deepseek":
            if not settings.DEEPSEEK_API_KEY:
                return (
                    "ИИ-ассистент пока не настроен: добавьте переменную DEEPSEEK_API_KEY в файл .env и перезапустите сервер.",
                    "",
                )
            return _ask_openai_compatible_chat_completions(
                base_url=settings.DEEPSEEK_BASE_URL,
                api_key=settings.DEEPSEEK_API_KEY,
                models=[settings.DEEPSEEK_MODEL],
                instructions=instructions,
                prompt=prompt,
                provider_name="DeepSeek",
            )

        if settings.AI_PROVIDER == "openai":
            if not settings.OPENAI_API_KEY:
                return (
                    "ИИ-ассистент пока не настроен: добавьте переменную OPENAI_API_KEY в файл .env и перезапустите сервер.",
                    "",
                )
            return _ask_openai_responses_api(
                instructions=instructions,
                prompt=prompt,
                previous_response_id=session.openai_previous_response_id,
            )

        return (
            f"Неизвестный AI_PROVIDER: {settings.AI_PROVIDER}. "
            "Используйте openrouter, groq, deepseek или openai."
        ), ""
    except AiProviderHTTPError as error:
        return f"Не удалось получить ответ ИИ-ассистента: {error}", ""
    except HTTPError as error:
        return f"Не удалось получить ответ ИИ-ассистента: {_format_http_error(error)}", ""
    except (IncompleteRead, URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        return f"Не удалось получить ответ ИИ-ассистента: {error}", ""


def _ask_openai_compatible_chat_completions(
    base_url: str,
    api_key: str,
    models: list[str],
    instructions: str,
    prompt: str,
    provider_name: str,
    extra_headers: dict | None = None,
) -> tuple[str, str]:
    last_error = None
    for model in models:
        for attempt in range(2):
            try:
                return _ask_single_chat_completion_model(
                    base_url=base_url,
                    api_key=api_key,
                    model=model,
                    instructions=instructions,
                    prompt=prompt,
                    provider_name=provider_name,
                    extra_headers=extra_headers,
                )
            except IncompleteRead as error:
                last_error = error
                if attempt == 0:
                    continue
                break
            except HTTPError as error:
                body = _read_http_error_body(error)
                last_error = AiProviderHTTPError(error.code, error.reason, body)
                if error.code == 404 and "No endpoints found" in body:
                    break
                raise last_error

    if last_error is not None:
        raise last_error
    return f"{provider_name}: не задана модель для запроса.", ""


def _ask_single_chat_completion_model(
    base_url: str,
    api_key: str,
    model: str,
    instructions: str,
    prompt: str,
    provider_name: str,
    extra_headers: dict | None = None,
) -> tuple[str, str]:
    payload = _chat_completion_payload(model, instructions, prompt)
    endpoint = base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)

    request = Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers=headers,
    )
    with urlopen(request, timeout=60) as response:
        data = json.loads(response.read().decode("utf-8"))

    choices = data.get("choices", [])
    if not choices:
        return f"{provider_name} вернул пустой ответ.", data.get("id", "")
    message = choices[0].get("message", {})
    content = message.get("content")
    if not content:
        return f"{provider_name} вернул пустой ответ.", data.get("id", "")
    return clean_assistant_text(content), data.get("id", "")


def clean_assistant_text(text: str) -> str:
    text = text.replace("**", "")
    text = text.replace("__", "")
    text = text.replace("`", "")
    text = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", text)
    text = re.sub(r"(?m)^\s{0,3}[-*]\s+", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _chat_completion_payload(model: str, instructions: str, prompt: str) -> dict:
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "temperature": 0.2,
        "max_tokens": 1200,
    }


def _openrouter_models() -> list[str]:
    models = [settings.OPENROUTER_MODEL, *settings.OPENROUTER_FALLBACK_MODELS]
    deduplicated = []
    for model in models:
        if model and model not in deduplicated:
            deduplicated.append(model)
    return deduplicated


def _ask_openai_responses_api(instructions: str, prompt: str, previous_response_id: str = "") -> tuple[str, str]:
    payload = {
        "model": settings.OPENAI_MODEL,
        "instructions": instructions,
        "input": prompt,
    }
    if previous_response_id:
        payload["previous_response_id"] = previous_response_id

    request = Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
            "Content-Type": "application/json",
        },
    )
    with urlopen(request, timeout=60) as response:
        data = json.loads(response.read().decode("utf-8"))

    return clean_assistant_text(_extract_response_text(data)), data.get("id", "")


def _extract_response_text(data: dict) -> str:
    if data.get("output_text"):
        return data["output_text"]

    parts = []
    for item in data.get("output", []):
        for content in item.get("content", []):
            text = content.get("text")
            if text:
                parts.append(text)
    return "\n".join(parts) or "ИИ-ассистент вернул пустой ответ."


def _format_http_error(error: HTTPError) -> str:
    body = _read_http_error_body(error)
    if not body:
        return f"HTTP Error {error.code}: {error.reason}"

    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return f"HTTP Error {error.code}: {error.reason}. {body[:500]}"

    message = data.get("error", {}).get("message") or data.get("message") or body
    return f"HTTP Error {error.code}: {error.reason}. {message}"


def _read_http_error_body(error: HTTPError) -> str:
    try:
        return error.read().decode("utf-8")
    except OSError:
        return ""


class AiProviderHTTPError(Exception):
    def __init__(self, code: int, reason: str, body: str):
        self.code = code
        self.reason = reason
        self.body = body
        super().__init__(self._format_message())

    def _format_message(self) -> str:
        if not self.body:
            return f"HTTP Error {self.code}: {self.reason}"

        try:
            data = json.loads(self.body)
        except json.JSONDecodeError:
            return f"HTTP Error {self.code}: {self.reason}. {self.body[:500]}"

        message = data.get("error", {}).get("message") or data.get("message") or self.body
        return f"HTTP Error {self.code}: {self.reason}. {message}"
