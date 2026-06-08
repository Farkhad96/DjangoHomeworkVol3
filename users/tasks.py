from datetime import timedelta

from celery import shared_task
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()


@shared_task
def block_inactive_users():
    threshold = timezone.now() - timedelta(days=30)
    return User.objects.filter(
        is_active=True,
        last_login__isnull=False,
        last_login__lt=threshold,
    ).update(is_active=False)
