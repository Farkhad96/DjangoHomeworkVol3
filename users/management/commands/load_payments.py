from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from materials.models import Course, Lesson
from users.models import Payment, User


class Command(BaseCommand):
    help = "Создает тестовые данные: пользователей, курсы, уроки и платежи"

    def handle(self, *args, **options):
        user, _ = User.objects.get_or_create(
            email="student@example.com",
            defaults={
                "first_name": "Иван",
                "last_name": "Иванов",
                "phone": "+79991234567",
                "city": "Москва",
            },
        )
        if not user.has_usable_password():
            user.set_password("testpass123")
            user.save()

        user2, _ = User.objects.get_or_create(
            email="maria@example.com",
            defaults={
                "first_name": "Мария",
                "last_name": "Петрова",
                "phone": "+79997654321",
                "city": "Санкт-Петербург",
            },
        )
        if not user2.has_usable_password():
            user2.set_password("testpass123")
            user2.save()

        course1, _ = Course.objects.get_or_create(
            title="Python Basics",
            owner=user,
            defaults={
                "description": "Базовый курс по Python",
                "price": Decimal("5000.00"),
            },
        )
        course2, _ = Course.objects.get_or_create(
            title="Django Advanced",
            owner=user2,
            defaults={
                "description": "Продвинутый курс по Django",
                "price": Decimal("7000.00"),
            },
        )

        lesson1, _ = Lesson.objects.get_or_create(
            course=course1,
            title="Введение в Python",
            defaults={
                "owner": user,
                "description": "Первый урок",
                "video_link": "https://youtube.com/watch?v=lesson1",
            },
        )
        lesson2, _ = Lesson.objects.get_or_create(
            course=course1,
            title="Переменные и типы данных",
            defaults={
                "owner": user,
                "description": "Второй урок",
                "video_link": "https://youtube.com/watch?v=lesson2",
            },
        )
        lesson3, _ = Lesson.objects.get_or_create(
            course=course2,
            title="DRF ViewSets",
            defaults={
                "owner": user2,
                "description": "Урок по ViewSets",
                "video_link": "https://youtube.com/watch?v=lesson3",
            },
        )

        now = timezone.now()
        payments_data = [
            {
                "user": user,
                "payment_date": now - timedelta(days=10),
                "course": course1,
                "lesson": None,
                "amount": Decimal("5000.00"),
                "payment_method": Payment.PAYMENT_METHOD_TRANSFER,
            },
            {
                "user": user,
                "payment_date": now - timedelta(days=5),
                "course": None,
                "lesson": lesson1,
                "amount": Decimal("500.00"),
                "payment_method": Payment.PAYMENT_METHOD_CASH,
            },
            {
                "user": user,
                "payment_date": now - timedelta(days=2),
                "course": None,
                "lesson": lesson2,
                "amount": Decimal("500.00"),
                "payment_method": Payment.PAYMENT_METHOD_TRANSFER,
            },
            {
                "user": user2,
                "payment_date": now - timedelta(days=7),
                "course": course2,
                "lesson": None,
                "amount": Decimal("7000.00"),
                "payment_method": Payment.PAYMENT_METHOD_CASH,
            },
            {
                "user": user2,
                "payment_date": now - timedelta(days=1),
                "course": None,
                "lesson": lesson3,
                "amount": Decimal("800.00"),
                "payment_method": Payment.PAYMENT_METHOD_TRANSFER,
            },
        ]

        created_count = 0
        for data in payments_data:
            _, created = Payment.objects.get_or_create(
                user=data["user"],
                payment_date=data["payment_date"],
                course=data["course"],
                lesson=data["lesson"],
                defaults={
                    "amount": data["amount"],
                    "payment_method": data["payment_method"],
                },
            )
            if created:
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Данные загружены. Создано новых платежей: {created_count}"
            )
        )
