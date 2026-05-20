from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.core.management.base import BaseCommand
from django.utils import timezone

from students.models import EducationalMaterial


class Command(BaseCommand):
    help = "Проверяет доступность ссылок учебных материалов."

    def add_arguments(self, parser):
        parser.add_argument("--timeout", type=int, default=8)

    def handle(self, *args, **options):
        timeout = options["timeout"]
        checked = 0
        verified = 0

        for material in EducationalMaterial.objects.order_by("id"):
            status_code = self._check_url(material.link, timeout)
            material.status_code = status_code
            material.last_checked_at = timezone.now()
            material.is_verified = status_code is not None and status_code < 400
            material.save(update_fields=["status_code", "last_checked_at", "is_verified"])
            checked += 1
            verified += int(material.is_verified)
            status = status_code if status_code is not None else "нет ответа"
            self.stdout.write(f"{material.title}: {status}")

        self.stdout.write(self.style.SUCCESS(f"Проверено: {checked}. Доступно: {verified}."))

    def _check_url(self, url, timeout):
        for method in ("HEAD", "GET"):
            request = Request(url, method=method, headers={"User-Agent": "EduRecommender/1.0"})
            try:
                with urlopen(request, timeout=timeout) as response:
                    return response.status
            except HTTPError as error:
                if method == "HEAD" and error.code in {403, 405}:
                    continue
                return error.code
            except URLError:
                return None
        return None
