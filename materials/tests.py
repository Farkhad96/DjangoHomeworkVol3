from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from rest_framework import serializers

from materials.models import Course, Lesson, Subscription
from materials.permissions import MODERATORS_GROUP
from materials.validators import YoutubeLinkValidator, validate_youtube_url

User = get_user_model()

YOUTUBE_URL = "https://www.youtube.com/watch?v=test123"
INVALID_URL = "https://vimeo.com/123456"


class MaterialsBaseTestCase(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@test.com",
            password="testpass123",
            first_name="Owner",
            last_name="User",
        )
        self.other_user = User.objects.create_user(
            email="other@test.com",
            password="testpass123",
            first_name="Other",
            last_name="User",
        )
        self.moderator = User.objects.create_user(
            email="moderator@test.com",
            password="testpass123",
            first_name="Moderator",
            last_name="User",
        )
        self.moderators_group, _ = Group.objects.get_or_create(name=MODERATORS_GROUP)
        self.moderator.groups.add(self.moderators_group)

        self.course = Course.objects.create(
            owner=self.owner,
            title="Python Course",
            description="Course description",
        )
        self.lesson = Lesson.objects.create(
            owner=self.owner,
            course=self.course,
            title="Lesson 1",
            description="Lesson description",
            video_link=YOUTUBE_URL,
        )

        self.lessons_list_url = reverse("lesson-list-create")
        self.lesson_detail_url = reverse("lesson-detail", kwargs={"pk": self.lesson.pk})
        self.courses_list_url = reverse("course-list")
        self.course_detail_url = reverse("course-detail", kwargs={"pk": self.course.pk})
        self.subscription_url = reverse("course-subscription")


class LessonCRUDTests(MaterialsBaseTestCase):
    def test_owner_can_create_lesson(self):
        self.client.force_authenticate(user=self.owner)
        data = {
            "course": self.course.pk,
            "title": "New Lesson",
            "description": "New description",
            "video_link": YOUTUBE_URL,
        }
        response = self.client.post(self.lessons_list_url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["owner"], self.owner.pk)

    def test_owner_can_list_own_lessons(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.get(self.lessons_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_owner_can_retrieve_own_lesson(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.get(self.lesson_detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Lesson 1")

    def test_owner_can_update_own_lesson(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.patch(
            self.lesson_detail_url,
            {"title": "Updated Lesson"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, "Updated Lesson")

    def test_owner_can_delete_own_lesson(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.delete(self.lesson_detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_other_user_cannot_see_foreign_lessons(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self.lessons_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)

    def test_other_user_cannot_update_foreign_lesson(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.patch(
            self.lesson_detail_url,
            {"title": "Hacked"},
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_other_user_cannot_delete_foreign_lesson(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.delete(self.lesson_detail_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_moderator_can_list_all_lessons(self):
        self.client.force_authenticate(user=self.moderator)
        response = self.client.get(self.lessons_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_moderator_can_update_any_lesson(self):
        self.client.force_authenticate(user=self.moderator)
        response = self.client.patch(
            self.lesson_detail_url,
            {"title": "Moderated"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_moderator_cannot_create_lesson(self):
        self.client.force_authenticate(user=self.moderator)
        data = {
            "course": self.course.pk,
            "title": "Mod Lesson",
            "description": "Desc",
            "video_link": YOUTUBE_URL,
        }
        response = self.client.post(self.lessons_list_url, data)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_moderator_cannot_delete_lesson(self):
        self.client.force_authenticate(user=self.moderator)
        response = self.client.delete(self.lesson_detail_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_user_cannot_access_lessons(self):
        response = self.client.get(self.lessons_list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class YoutubeValidatorUnitTests(APITestCase):
    def test_validate_youtube_url_accepts_youtube(self):
        self.assertEqual(validate_youtube_url(YOUTUBE_URL), YOUTUBE_URL)

    def test_validate_youtube_url_rejects_external(self):
        with self.assertRaises(serializers.ValidationError):
            validate_youtube_url(INVALID_URL)

    def test_youtube_link_validator_class(self):
        validator = YoutubeLinkValidator(field="video_link")
        with self.assertRaises(serializers.ValidationError):
            validator({"video_link": INVALID_URL}, serializer=None)


class YoutubeValidatorTests(MaterialsBaseTestCase):
    def test_lesson_rejects_non_youtube_video_link(self):
        self.client.force_authenticate(user=self.owner)
        data = {
            "course": self.course.pk,
            "title": "Bad Lesson",
            "description": "Desc",
            "video_link": INVALID_URL,
        }
        response = self.client.post(self.lessons_list_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("video_link", response.data)

    def test_lesson_rejects_external_link_in_description(self):
        self.client.force_authenticate(user=self.owner)
        data = {
            "course": self.course.pk,
            "title": "Bad Lesson",
            "description": f"Watch here: {INVALID_URL}",
            "video_link": YOUTUBE_URL,
        }
        response = self.client.post(self.lessons_list_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_course_rejects_external_link_in_description(self):
        self.client.force_authenticate(user=self.owner)
        data = {
            "title": "Bad Course",
            "description": f"Link: {INVALID_URL}",
        }
        response = self.client.post(self.courses_list_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_lesson_accepts_youtube_link(self):
        self.client.force_authenticate(user=self.owner)
        data = {
            "course": self.course.pk,
            "title": "Good Lesson",
            "description": f"Watch: {YOUTUBE_URL}",
            "video_link": YOUTUBE_URL,
        }
        response = self.client.post(self.lessons_list_url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)


class SubscriptionTests(MaterialsBaseTestCase):
    def test_user_can_subscribe_to_course(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.post(
            self.subscription_url,
            {"course_id": self.course.pk},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "подписка добавлена")
        self.assertTrue(
            Subscription.objects.filter(
                user=self.other_user,
                course=self.course,
            ).exists()
        )

    def test_user_can_unsubscribe_from_course(self):
        Subscription.objects.create(user=self.other_user, course=self.course)
        self.client.force_authenticate(user=self.other_user)
        response = self.client.post(
            self.subscription_url,
            {"course_id": self.course.pk},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "подписка удалена")
        self.assertFalse(
            Subscription.objects.filter(
                user=self.other_user,
                course=self.course,
            ).exists()
        )

    def test_subscription_requires_course_id(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.post(self.subscription_url, {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_subscription_returns_404_for_missing_course(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.post(self.subscription_url, {"course_id": 9999})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_course_shows_subscription_flag(self):
        Subscription.objects.create(user=self.owner, course=self.course)
        self.client.force_authenticate(user=self.owner)
        response = self.client.get(self.course_detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["is_subscribed"])

    def test_course_shows_not_subscribed_flag(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.get(self.course_detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["is_subscribed"])


class PaginationTests(MaterialsBaseTestCase):
    def setUp(self):
        super().setUp()
        for index in range(12):
            Lesson.objects.create(
                owner=self.owner,
                course=self.course,
                title=f"Lesson {index + 2}",
                description="Desc",
                video_link=YOUTUBE_URL,
            )

    def test_lessons_pagination(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.get(self.lessons_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 13)
        self.assertEqual(len(response.data["results"]), 10)
        self.assertIsNotNone(response.data["next"])

    def test_lessons_custom_page_size(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.get(f"{self.lessons_list_url}?page_size=5")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 5)

    def test_courses_pagination(self):
        for index in range(11):
            Course.objects.create(
                owner=self.owner,
                title=f"Course {index}",
                description="Desc",
            )
        self.client.force_authenticate(user=self.owner)
        response = self.client.get(self.courses_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 12)
        self.assertEqual(len(response.data["results"]), 10)


class CourseAccessTests(MaterialsBaseTestCase):
    def test_owner_can_create_course(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(
            self.courses_list_url,
            {"title": "New Course", "description": "Desc"},
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_moderator_cannot_create_course(self):
        self.client.force_authenticate(user=self.moderator)
        response = self.client.post(
            self.courses_list_url,
            {"title": "Mod Course", "description": "Desc"},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_moderator_can_update_course(self):
        self.client.force_authenticate(user=self.moderator)
        response = self.client.patch(
            self.course_detail_url,
            {"title": "Moderated Course"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_moderator_cannot_delete_course(self):
        self.client.force_authenticate(user=self.moderator)
        response = self.client.delete(self.course_detail_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_can_delete_course(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.delete(self.course_detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
