from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from materials.models import Course, Lesson, Subscription
from materials.tasks import send_course_update_email
from users.tasks import block_inactive_users

User = get_user_model()


@override_settings(CELERY_TASK_ALWAYS_EAGER=True)
class CourseUpdateNotificationTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@test.com", password="testpass123"
        )
        self.subscriber = User.objects.create_user(
            email="subscriber@test.com", password="testpass123"
        )
        self.course = Course.objects.create(
            owner=self.owner,
            title="Python",
            description="Desc",
        )
        Subscription.objects.create(user=self.subscriber, course=self.course)
        self.client.force_authenticate(user=self.owner)
        self.course_url = reverse("course-detail", kwargs={"pk": self.course.pk})
        self.lesson = Lesson.objects.create(
            owner=self.owner,
            course=self.course,
            title="L1",
            description="D",
            video_link="https://www.youtube.com/watch?v=test",
        )
        self.lesson_url = reverse("lesson-detail", kwargs={"pk": self.lesson.pk})

    def test_course_update_sends_email_to_subscribers(self):
        response = self.client.patch(self.course_url, {"title": "Updated"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(self.subscriber.email, mail.outbox[0].to)
        self.course.refresh_from_db()
        self.assertIsNotNone(self.course.updated_at)

    def test_course_update_skips_email_within_four_hours(self):
        self.course.updated_at = timezone.now() - timedelta(hours=2)
        self.course.save()
        response = self.client.patch(self.course_url, {"title": "Again"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)

    def test_lesson_update_sends_email_if_course_not_updated_recently(self):
        self.course.updated_at = timezone.now() - timedelta(hours=5)
        self.course.save()
        response = self.client.patch(self.lesson_url, {"title": "Updated lesson"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)

    def test_lesson_update_skips_email_within_four_hours(self):
        self.course.updated_at = timezone.now() - timedelta(hours=1)
        self.course.save()
        response = self.client.patch(self.lesson_url, {"title": "Updated lesson"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)


class CeleryTasksTests(APITestCase):
    def setUp(self):
        self.user_active = User.objects.create_user(
            email="active@test.com",
            password="testpass123",
        )
        self.user_active.last_login = timezone.now() - timedelta(days=10)
        self.user_active.save(update_fields=["last_login"])

        self.user_inactive = User.objects.create_user(
            email="inactive@test.com",
            password="testpass123",
        )
        self.user_inactive.last_login = timezone.now() - timedelta(days=40)
        self.user_inactive.save(update_fields=["last_login"])

        self.course = Course.objects.create(
            owner=self.user_active,
            title="Course",
            description="Desc",
        )
        Subscription.objects.create(user=self.user_inactive, course=self.course)

    def test_send_course_update_email_task(self):
        count = send_course_update_email(self.course.id)
        self.assertEqual(count, 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_block_inactive_users_batch(self):
        blocked_count = block_inactive_users()
        self.assertEqual(blocked_count, 1)
        self.user_active.refresh_from_db()
        self.user_inactive.refresh_from_db()
        self.assertTrue(self.user_active.is_active)
        self.assertFalse(self.user_inactive.is_active)

    @patch("materials.tasks.send_course_update_email.delay")
    def test_notification_triggered_after_successful_update(self, mock_delay):
        self.client.force_authenticate(user=self.user_active)
        url = reverse("course-detail", kwargs={"pk": self.course.pk})
        response = self.client.patch(url, {"title": "New title"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_delay.assert_called_once_with(self.course.id)
