from datetime import date

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand

from students.models import EducationalMaterial, Grade, StudentProfile, Subject, Topic
from students.services import build_recommendations_for_student


class Command(BaseCommand):
    help = "Заполняет базу демонстрационными данными для дипломного проекта."

    def handle(self, *args, **options):
        student_group, _ = Group.objects.get_or_create(name="Студент")
        teacher_group, _ = Group.objects.get_or_create(name="Преподаватель")

        sergey_user = self._create_user("sergey", "Сергей", "Иванов", student_group)
        anna_user = self._create_user("anna", "Анна", "Петрова", student_group)
        self._create_user("teacher", "Ирина", "Смирнова", teacher_group, is_staff=True)

        sergey, _ = StudentProfile.objects.update_or_create(
            user=sergey_user,
            defaults={"full_name": "Сергей Иванов", "group": "ИС-21"},
        )
        anna, _ = StudentProfile.objects.update_or_create(
            user=anna_user,
            defaults={"full_name": "Анна Петрова", "group": "ИС-21"},
        )

        subjects = {
            name: Subject.objects.get_or_create(name=name)[0]
            for name in ["Математика", "Информатика", "Физика"]
        }

        topics = {
            "Логарифмы": Topic.objects.get_or_create(subject=subjects["Математика"], name="Логарифмы")[0],
            "Производные": Topic.objects.get_or_create(subject=subjects["Математика"], name="Производные")[0],
            "SQL": Topic.objects.get_or_create(subject=subjects["Информатика"], name="SQL")[0],
            "Алгоритмы": Topic.objects.get_or_create(subject=subjects["Информатика"], name="Алгоритмы")[0],
            "Механика": Topic.objects.get_or_create(subject=subjects["Физика"], name="Механика")[0],
        }

        self._create_grade(sergey, subjects["Математика"], topics["Логарифмы"], 2, date(2026, 2, 15), "Тест по логарифмам")
        self._create_grade(sergey, subjects["Математика"], topics["Производные"], 4, date(2026, 2, 18), "Контрольная работа")
        self._create_grade(sergey, subjects["Информатика"], topics["SQL"], 3, date(2026, 2, 20), "Практическая работа")
        self._create_grade(sergey, subjects["Информатика"], topics["Алгоритмы"], 5, date(2026, 2, 24), "Лабораторная работа")
        self._create_grade(sergey, subjects["Физика"], topics["Механика"], 4, date(2026, 2, 27), "Решение задач")

        self._create_grade(anna, subjects["Математика"], topics["Логарифмы"], 5, date(2026, 2, 15), "Тест по логарифмам")
        self._create_grade(anna, subjects["Математика"], topics["Производные"], 4, date(2026, 2, 18), "Контрольная работа")
        self._create_grade(anna, subjects["Информатика"], topics["SQL"], 5, date(2026, 2, 20), "Практическая работа")
        self._create_grade(anna, subjects["Физика"], topics["Механика"], 3, date(2026, 2, 27), "Решение задач")

        self._create_material(
            topics["Логарифмы"],
            "Логарифмы: базовый учебный конспект",
            "Краткое объяснение свойств логарифмов и типовых преобразований.",
            "https://ru.wikipedia.org/wiki/Логарифм",
            EducationalMaterial.BOOK,
        )
        self._create_material(
            topics["Логарифмы"],
            "Разбор ошибок при решении логарифмических уравнений",
            "Статья с примерами частых ошибок и корректными решениями.",
            "https://www.khanacademy.org/math/algebra2/x2ec2f6f830c9fb89:logs",
            EducationalMaterial.ARTICLE,
        )
        self._create_material(
            topics["Логарифмы"],
            "Видео: логарифмы с нуля",
            "Пошаговый видеоурок по определению и свойствам логарифмов.",
            "https://www.youtube.com/results?search_query=логарифмы+с+нуля",
            EducationalMaterial.VIDEO,
        )
        self._create_material(
            topics["Логарифмы"],
            "Практикум по логарифмам",
            "Набор упражнений для закрепления вычислений и преобразований.",
            "https://mathb-ege.sdamgia.ru/test?theme=138",
            EducationalMaterial.PRACTICE,
        )
        self._create_material(
            topics["SQL"],
            "SQL SELECT и фильтрация данных",
            "Практические задания по выборке, сортировке и условиям WHERE.",
            "https://www.postgresql.org/docs/current/queries-table-expressions.html",
            EducationalMaterial.TASKS,
        )
        self._create_material(
            topics["Алгоритмы"],
            "Базовые алгоритмы сортировки",
            "Краткий обзор сортировок и оценок сложности.",
            "https://ru.wikipedia.org/wiki/Алгоритм_сортировки",
            EducationalMaterial.ARTICLE,
        )
        self._create_material(
            topics["Механика"],
            "Задачи по кинематике",
            "Подборка задач на движение, скорость и ускорение.",
            "https://phys-ege.sdamgia.ru/test?theme=178",
            EducationalMaterial.TASKS,
        )

        sergey_result = build_recommendations_for_student(sergey)
        anna_result = build_recommendations_for_student(anna)

        self.stdout.write(self.style.SUCCESS("Демонстрационные данные загружены."))
        self.stdout.write("Логины студентов: sergey / student123, anna / student123.")
        self.stdout.write("Преподаватель: teacher / teacher123.")
        self.stdout.write(
            f"Создано новых рекомендаций: {len(sergey_result['created_recommendations']) + len(anna_result['created_recommendations'])}."
        )

    def _create_user(self, username, first_name, last_name, group, is_staff=False):
        password = "teacher123" if is_staff else "student123"
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "first_name": first_name,
                "last_name": last_name,
                "email": f"{username}@example.com",
                "is_staff": is_staff,
            },
        )
        if created:
            user.set_password(password)
        user.first_name = first_name
        user.last_name = last_name
        user.is_staff = is_staff
        user.save()
        user.groups.add(group)
        return user

    def _create_grade(self, student, subject, topic, value, grade_date, comment):
        Grade.objects.update_or_create(
            student=student,
            subject=subject,
            topic=topic,
            date=grade_date,
            comment=comment,
            defaults={
                "value": value,
                "reason": comment,
                "assessment_type": Grade.TEST if "Тест" in comment else Grade.HOMEWORK,
            },
        )

    def _create_material(self, topic, title, description, link, material_type):
        EducationalMaterial.objects.update_or_create(
            topic=topic,
            title=title,
            defaults={
                "description": description,
                "link": link,
                "material_type": material_type,
                "is_verified": True,
            },
        )
