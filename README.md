# Edu Recommender

Демонстрационный Django-модуль для дипломной работы на тему «Система рекомендаций образовательного контента на основе анализа успеваемости».

Проект показывает простой личный кабинет студента, где отображаются дисциплины, оценки, средний балл, проблемные темы, уведомления и персональные рекомендации учебных материалов.

## Технологии

- Python
- Django
- SQLite
- HTML/CSS
- Bootstrap

## Установка

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Миграции и запуск

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo
python manage.py runserver
```

## ИИ-ассистент

Для работы ИИ-ассистента создайте файл `.env` в корне проекта рядом с `manage.py`:

```env
AI_PROVIDER=openrouter
OPENROUTER_API_KEY=ваш_ключ_openrouter
OPENROUTER_MODEL=openrouter/free
OPENROUTER_FALLBACK_MODELS=openrouter/free,meta-llama/llama-3.2-3b-instruct:free,meta-llama/llama-3.3-8b-instruct:free
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_SITE_URL=http://127.0.0.1:8000
OPENROUTER_APP_NAME=Edu Recommender
```

После изменения `.env` перезапустите сервер:

```bash
python manage.py runserver
```

После запуска откройте:

- личный кабинет: http://127.0.0.1:8000/
- вход: http://127.0.0.1:8000/login/
- админ-панель: http://127.0.0.1:8000/admin/

Демо-пользователи после выполнения `seed_demo`:

- `sergey` / `student123`
- `anna` / `student123`
- `teacher` / `teacher123`

## Основные страницы

- `/login/` - вход пользователя.
- `/logout/` - выход пользователя.
- `/` - dashboard студента.
- `/grades/` - таблица оценок и средние баллы по дисциплинам.
- `/recommendations/` - персональные рекомендации и материалы по проблемным темам.
- `/materials/` - каталог учебных материалов.
- `/notifications/` - список уведомлений.
- `/admin/` - администрирование моделей.

## Модели

- `StudentProfile` - профиль студента, связанный с пользователем Django.
- `Subject` - дисциплина.
- `Topic` - тема внутри дисциплины.
- `Grade` - оценка студента по дисциплине и теме.
- `EducationalMaterial` - учебный материал по теме.
- `Recommendation` - рекомендация для студента.
- `Notification` - уведомление в личном кабинете.

## Алгоритм рекомендаций

Алгоритм находится в `students/services.py`.

1. Получает оценки конкретного студента.
2. Выбирает оценки `<= 3`.
3. Группирует низкие оценки по темам и определяет минимальную оценку по каждой теме.
4. Для оценки `2` задаёт высокий приоритет, для оценки `3` - средний.
5. Проверяет, есть ли уже активная рекомендация по этой теме.
6. Если активной рекомендации нет, создаёт рекомендацию и уведомление.
7. Материалы подтягиваются по связи с темой и показываются на странице рекомендаций.

Такой подход демонстрирует работу рекомендательного модуля без попытки заменить полноценный личный кабинет вуза.
