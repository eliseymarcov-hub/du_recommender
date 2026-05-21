from datetime import date

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand

from students.models import EducationalMaterial, Grade, StudentProfile, Subject, TeacherProfile, Topic
from students.services import build_recommendations_for_student


class Command(BaseCommand):
    help = "Заполняет базу демонстрационными данными для дипломного проекта."

    def handle(self, *args, **options):
        student_group, _ = Group.objects.get_or_create(name="Студент")
        teacher_group, _ = Group.objects.get_or_create(name="Преподаватель")

        sergey_user = self._create_user("sergey", "Сергей", "Иванов", student_group)
        anna_user = self._create_user("anna", "Анна", "Петрова", student_group)
        dmitry_user = self._create_user("dmitry", "Дмитрий", "Соколов", student_group)
        maria_user = self._create_user("maria", "Мария", "Кузнецова", student_group)
        alina_user = self._create_user("alina", "Алина", "Морозова", student_group)
        math_teacher_user = self._create_user("teacher_math", "Ирина", "Смирнова", teacher_group, is_staff=True)
        informatics_teacher_user = self._create_user("teacher_info", "Павел", "Орлов", teacher_group, is_staff=True)
        physics_teacher_user = self._create_user("teacher_physics", "Елена", "Волкова", teacher_group, is_staff=True)
        profile_teacher_user = self._create_user("teacher_profile", "Олег", "Никитин", teacher_group, is_staff=True)
        legacy_teacher_user = self._create_user("teacher", "Ирина", "Смирнова", teacher_group, is_staff=True)

        sergey, _ = StudentProfile.objects.update_or_create(
            user=sergey_user,
            defaults={"full_name": "Сергей Иванов", "group": "ИС-21", "is_approved": True},
        )
        anna, _ = StudentProfile.objects.update_or_create(
            user=anna_user,
            defaults={"full_name": "Анна Петрова", "group": "ИС-21", "is_approved": True},
        )
        dmitry, _ = StudentProfile.objects.update_or_create(
            user=dmitry_user,
            defaults={"full_name": "Дмитрий Соколов", "group": "ИС-22", "is_approved": True},
        )
        maria, _ = StudentProfile.objects.update_or_create(
            user=maria_user,
            defaults={"full_name": "Мария Кузнецова", "group": "ИС-22", "is_approved": True},
        )
        alina, _ = StudentProfile.objects.update_or_create(
            user=alina_user,
            defaults={"full_name": "Алина Морозова", "group": "ПИ-21", "is_approved": True},
        )

        subjects = {
            name: Subject.objects.get_or_create(name=name)[0]
            for name in [
                "Математика",
                "Информатика",
                "Физика",
                "Базы данных",
                "Программирование",
                "Веб-разработка",
                "Дискретная математика",
            ]
        }

        self._create_teacher_profile(math_teacher_user, "Ирина Смирнова", [subjects["Математика"], subjects["Дискретная математика"]])
        self._create_teacher_profile(informatics_teacher_user, "Павел Орлов", [subjects["Информатика"], subjects["Базы данных"]])
        self._create_teacher_profile(physics_teacher_user, "Елена Волкова", [subjects["Физика"]])
        self._create_teacher_profile(profile_teacher_user, "Олег Никитин", [subjects["Программирование"], subjects["Веб-разработка"]])
        self._create_teacher_profile(legacy_teacher_user, "Ирина Смирнова", [subjects["Математика"], subjects["Дискретная математика"]])

        topics = {
            "Логарифмы": Topic.objects.get_or_create(subject=subjects["Математика"], name="Логарифмы")[0],
            "Производные": Topic.objects.get_or_create(subject=subjects["Математика"], name="Производные")[0],
            "SQL": Topic.objects.get_or_create(subject=subjects["Информатика"], name="SQL")[0],
            "Алгоритмы": Topic.objects.get_or_create(subject=subjects["Информатика"], name="Алгоритмы")[0],
            "Механика": Topic.objects.get_or_create(subject=subjects["Физика"], name="Механика")[0],
            "Нормализация БД": Topic.objects.get_or_create(subject=subjects["Базы данных"], name="Нормализация БД")[0],
            "Python функции": Topic.objects.get_or_create(subject=subjects["Программирование"], name="Python функции")[0],
            "HTML и CSS": Topic.objects.get_or_create(subject=subjects["Веб-разработка"], name="HTML и CSS")[0],
            "Графы": Topic.objects.get_or_create(subject=subjects["Дискретная математика"], name="Графы")[0],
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
        self._create_grade(dmitry, subjects["Базы данных"], topics["Нормализация БД"], 3, date(2026, 3, 4), "Практическая работа")
        self._create_grade(dmitry, subjects["Программирование"], topics["Python функции"], 4, date(2026, 3, 7), "Лабораторная работа")
        self._create_grade(maria, subjects["Веб-разработка"], topics["HTML и CSS"], 2, date(2026, 3, 10), "Домашняя работа")
        self._create_grade(maria, subjects["Дискретная математика"], topics["Графы"], 3, date(2026, 3, 12), "Тест по графам")
        self._create_grade(alina, subjects["Программирование"], topics["Python функции"], 5, date(2026, 3, 14), "Лабораторная работа")
        self._create_grade(alina, subjects["Базы данных"], topics["Нормализация БД"], 4, date(2026, 3, 16), "Контрольная работа")

        self._create_material(
            topics["Логарифмы"],
            "Логарифмы: базовый учебный конспект",
            "Краткое объяснение свойств логарифмов и типовых преобразований.",
            "https://ru.wikipedia.org/wiki/Логарифм",
            EducationalMaterial.BOOK,
        )
        self._create_material(
            topics["Логарифмы"],
            "Логарифмы: теория и свойства",
            "Русскоязычный справочник по определению и свойствам логарифмов.",
            "https://ru.onlinemschool.com/math/library/logarithm/",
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
            "SQL Academy: тренажер SQL",
            "Интерактивные задания по SELECT, WHERE, сортировке и объединению таблиц.",
            "https://sql-academy.org/ru/trainer",
            EducationalMaterial.TASKS,
        )
        self._create_material(
            topics["SQL"],
            "Учебник SQL на русском",
            "Последовательное объяснение базовых SQL-запросов с примерами.",
            "https://sql-tutorial.ru/ru/book/",
            EducationalMaterial.BOOK,
        )
        self._create_material(
            topics["SQL"],
            "Metanit: основы SQL",
            "Раздел с теорией по выборке, фильтрации и работе с таблицами.",
            "https://metanit.com/sql/",
            EducationalMaterial.ARTICLE,
        )
        self._create_material(
            topics["Алгоритмы"],
            "Алгоритмы: базовая теория",
            "Теоретический материал о понятии алгоритма, свойствах и способах описания.",
            "https://ru.wikipedia.org/wiki/Алгоритм",
            EducationalMaterial.BOOK,
        )
        self._create_material(
            topics["Алгоритмы"],
            "Алгоритмы сортировки: теория",
            "Краткий обзор сортировок, принципов работы и оценок сложности.",
            "https://ru.wikipedia.org/wiki/Алгоритм_сортировки",
            EducationalMaterial.ARTICLE,
        )
        self._create_material(
            topics["Алгоритмы"],
            "Алгоритмы и структуры данных на Stepik",
            "Каталог русскоязычных курсов по алгоритмам и программированию.",
            "https://stepik.org/catalog/search?free=true&q=алгоритмы",
            EducationalMaterial.VIDEO,
        )
        self._create_material(
            topics["Алгоритмы"],
            "E-olymp: задачи по алгоритмам",
            "Практические задачи для тренировки алгоритмического мышления.",
            "https://www.eolymp.com/ru/problems",
            EducationalMaterial.PRACTICE,
        )
        self._create_material(
            topics["Механика"],
            "Задачи по кинематике",
            "Подборка задач на движение, скорость и ускорение.",
            "https://phys-ege.sdamgia.ru/test?theme=178",
            EducationalMaterial.TASKS,
        )
        self._create_material(
            topics["Механика"],
            "AFPortal: кинематика",
            "Задачи по механике с подробными решениями.",
            "https://www.afportal.ru/physics/task/kinematics",
            EducationalMaterial.TASKS,
        )
        self._create_material(
            topics["Механика"],
            "Механика: теория",
            "Теоретический материал по механике, движению, скорости, ускорению и силам.",
            "https://ru.wikipedia.org/wiki/Механика",
            EducationalMaterial.BOOK,
        )
        self._create_material(
            topics["Механика"],
            "Физика: формулы и задачи",
            "Справочные материалы и задачи по основным разделам физики.",
            "https://fizikazadachi.ru/",
            EducationalMaterial.ARTICLE,
        )
        self._create_material(
            topics["Нормализация БД"],
            "Нормализация баз данных",
            "Теория нормальных форм и примеры проектирования таблиц.",
            "https://ru.wikipedia.org/wiki/Нормализация_базы_данных",
            EducationalMaterial.BOOK,
        )
        self._create_material(
            topics["Нормализация БД"],
            "Metanit: проектирование баз данных",
            "Русскоязычный материал по структуре таблиц, ключам и связям.",
            "https://metanit.com/sql/tutorial/1.3.php",
            EducationalMaterial.ARTICLE,
        )
        self._create_material(
            topics["Python функции"],
            "Python: функции",
            "Теория объявления функций, аргументов и возвращаемых значений.",
            "https://metanit.com/python/tutorial/2.7.php",
            EducationalMaterial.BOOK,
        )
        self._create_material(
            topics["Python функции"],
            "Python: практические задания",
            "Задачи для тренировки функций и базового синтаксиса.",
            "https://pythontutor.ru/lessons/functions/",
            EducationalMaterial.PRACTICE,
        )
        self._create_material(
            topics["HTML и CSS"],
            "HTML Academy: основы HTML и CSS",
            "Интерактивные русскоязычные материалы по верстке.",
            "https://htmlacademy.ru/courses/basic-html-css",
            EducationalMaterial.PRACTICE,
        )
        self._create_material(
            topics["HTML и CSS"],
            "Дока: HTML",
            "Теоретические статьи по HTML, тегам и структуре страницы.",
            "https://doka.guide/html/",
            EducationalMaterial.BOOK,
        )
        self._create_material(
            topics["Графы"],
            "Теория графов",
            "Базовые понятия графов, вершин, ребер и связности.",
            "https://ru.wikipedia.org/wiki/Теория_графов",
            EducationalMaterial.BOOK,
        )
        self._create_material(
            topics["Графы"],
            "Графы: задачи",
            "Практические задачи по графам и алгоритмам обхода.",
            "https://www.eolymp.com/ru/problems?search=граф",
            EducationalMaterial.PRACTICE,
        )

        sergey_result = build_recommendations_for_student(sergey)
        anna_result = build_recommendations_for_student(anna)

        self.stdout.write(self.style.SUCCESS("Демонстрационные данные загружены."))
        self.stdout.write("Логины студентов: sergey, anna, dmitry, maria, alina / student123.")
        self.stdout.write("Преподаватели: teacher_math, teacher_info, teacher_physics, teacher_profile / teacher123.")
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

    def _create_teacher_profile(self, user, full_name, subjects):
        profile, _ = TeacherProfile.objects.update_or_create(
            user=user,
            defaults={"full_name": full_name, "is_approved": True},
        )
        profile.subjects.set(subjects)
        return profile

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
