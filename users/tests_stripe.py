from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from materials.models import Course
from users.models import Payment

User = get_user_model()

STRIPE_MOCKS = {
    "create_product": {"id": "prod_test123", "name": "Python Course"},
    "create_price": {"id": "price_test123", "unit_amount": 500000, "currency": "rub"},
    "create_session": {
        "id": "cs_test123",
        "url": "https://checkout.stripe.com/pay/cs_test123",
        "status": "open",
    },
    "retrieve_session": {
        "id": "cs_test123",
        "status": "complete",
        "payment_status": "paid",
        "url": "https://checkout.stripe.com/pay/cs_test123",
    },
}


class StripePaymentTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="buyer@test.com",
            password="testpass123",
        )
        self.course = Course.objects.create(
            owner=self.user,
            title="Python Course",
            description="Description",
            price=Decimal("5000.00"),
        )
        self.create_url = reverse("stripe-payment-create")
        self.client.force_authenticate(user=self.user)

    @patch("users.views.create_checkout_session", return_value=STRIPE_MOCKS["create_session"])
    @patch("users.views.create_price", return_value=STRIPE_MOCKS["create_price"])
    @patch("users.views.create_product", return_value=STRIPE_MOCKS["create_product"])
    def test_create_stripe_payment(self, *_mocks):
        response = self.client.post(self.create_url, {"course_id": self.course.pk})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("payment_url", response.data)
        self.assertEqual(
            response.data["payment_url"],
            "https://checkout.stripe.com/pay/cs_test123",
        )
        self.assertEqual(response.data["stripe_product_id"], "prod_test123")
        self.assertEqual(response.data["stripe_price_id"], "price_test123")
        self.assertEqual(response.data["stripe_session_id"], "cs_test123")

        payment = Payment.objects.get(pk=response.data["id"])
        self.assertEqual(payment.user, self.user)
        self.assertEqual(payment.course, self.course)
        self.assertEqual(payment.payment_method, Payment.PAYMENT_METHOD_STRIPE)

    def test_create_stripe_payment_without_price(self):
        self.course.price = Decimal("0")
        self.course.save()
        response = self.client.post(self.create_url, {"course_id": self.course.pk})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("users.views.create_product")
    def test_stripe_error_handling(self, mock_product):
        from users.services.stripe_service import StripeServiceError

        mock_product.side_effect = StripeServiceError("Некорректный запрос к Stripe", 400)
        response = self.client.post(self.create_url, {"course_id": self.course.pk})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", response.data)

    @patch("users.views.retrieve_checkout_session", return_value=STRIPE_MOCKS["retrieve_session"])
    def test_stripe_payment_status(self, _mock):
        payment = Payment.objects.create(
            user=self.user,
            payment_date=timezone.now(),
            course=self.course,
            amount=Decimal("5000.00"),
            payment_method=Payment.PAYMENT_METHOD_STRIPE,
            stripe_product_id="prod_test123",
            stripe_price_id="price_test123",
            stripe_session_id="cs_test123",
            payment_url="https://checkout.stripe.com/pay/cs_test123",
        )
        url = reverse("stripe-payment-status", kwargs={"pk": payment.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["stripe_status"], Payment.STATUS_PAID)
        payment.refresh_from_db()
        self.assertEqual(payment.stripe_status, Payment.STATUS_PAID)
