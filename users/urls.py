from django.urls import path, include
from rest_framework.routers import DefaultRouter

from users.views import (
    PaymentViewSet,
    StripePaymentCreateAPIView,
    StripePaymentStatusAPIView,
    UserViewSet,
)

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")
router.register("payments", PaymentViewSet, basename="payment")

urlpatterns = [
    path(
        "payments/stripe/",
        StripePaymentCreateAPIView.as_view(),
        name="stripe-payment-create",
    ),
    path(
        "payments/stripe/<int:pk>/status/",
        StripePaymentStatusAPIView.as_view(),
        name="stripe-payment-status",
    ),
    path("", include(router.urls)),
]
