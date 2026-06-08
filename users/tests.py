from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from materials.models import Course

User = get_user_model()


class UserEndpointsTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="user@test.com",
            password="testpass123",
            first_name="Test",
            last_name="User",
        )
        self.other_user = User.objects.create_user(
            email="other@test.com",
            password="testpass123",
            first_name="Other",
            last_name="Person",
        )
        self.register_url = reverse("user-list")
        self.token_url = reverse("token_obtain_pair")
        self.payments_url = reverse("payment-list")

    def test_user_registration(self):
        response = self.client.post(
            self.register_url,
            {
                "email": "new@test.com",
                "password": "testpass123",
                "first_name": "New",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_duplicate_registration_returns_error(self):
        response = self.client.post(
            self.register_url,
            {
                "email": "user@test.com",
                "password": "testpass123",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_token_obtain_pair(self):
        response = self.client.post(
            self.token_url,
            {"email": "user@test.com", "password": "testpass123"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_user_can_view_other_profile_without_private_fields(self):
        self.client.force_authenticate(user=self.user)
        url = reverse("user-detail", kwargs={"pk": self.other_user.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn("last_name", response.data)
        self.assertNotIn("payments", response.data)

    def test_user_can_update_own_profile(self):
        self.client.force_authenticate(user=self.user)
        url = reverse("user-detail", kwargs={"pk": self.user.pk})
        response = self.client.patch(url, {"city": "Moscow"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["city"], "Moscow")

    def test_user_cannot_update_other_profile(self):
        self.client.force_authenticate(user=self.user)
        url = reverse("user-detail", kwargs={"pk": self.other_user.pk})
        response = self.client.patch(url, {"city": "Hack"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_payments_list_requires_authentication(self):
        response = self.client.get(self.payments_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_payments_list_for_authenticated_user(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.payments_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
