from datetime import timedelta

from django.utils import timezone

NOTIFICATION_COOLDOWN = timedelta(hours=4)


def should_send_course_notification(course):
    if course.updated_at is None:
        return True
    return timezone.now() - course.updated_at >= NOTIFICATION_COOLDOWN


def trigger_course_update_notification(course):
    from materials.models import Course
    from materials.tasks import send_course_update_email

    send_course_update_email.delay(course.id)
    Course.objects.filter(pk=course.pk).update(updated_at=timezone.now())
