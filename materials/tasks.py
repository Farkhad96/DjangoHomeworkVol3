from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from materials.models import Course, Subscription


@shared_task
def send_course_update_email(course_id):
    course = Course.objects.get(pk=course_id)
    subscriber_emails = list(
        Subscription.objects.filter(course=course)
        .select_related("user")
        .values_list("user__email", flat=True)
    )

    if not subscriber_emails:
        return 0

    sent_count = 0
    for email in subscriber_emails:
        send_mail(
            subject=f"Обновление курса: {course.title}",
            message=(
                f'Курс "{course.title}" был обновлён.\n'
                f"Зайдите на платформу, чтобы посмотреть изменения."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
        sent_count += 1

    return sent_count
