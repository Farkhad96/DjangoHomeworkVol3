from django.contrib.auth import get_user_model
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, response, viewsets
from rest_framework_simplejwt.views import TokenObtainPairView

from users.filters import PaymentFilter
from users.models import Payment
from users.permissions import IsOwnerProfile
from users.serializers import (
    CustomTokenObtainPairSerializer,
    PaymentSerializer,
    UserPublicSerializer,
    UserRegisterSerializer,
    UserSerializer,
)

User = get_user_model()


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.prefetch_related("payments")

    def get_serializer_class(self):
        if self.action == "create":
            return UserRegisterSerializer
        return UserSerializer

    def _serialize_user(self, user):
        if user == self.request.user:
            return UserSerializer(user, context=self.get_serializer_context()).data
        return UserPublicSerializer(user, context=self.get_serializer_context()).data

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        return response.Response([self._serialize_user(user) for user in queryset])

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        return response.Response(self._serialize_user(instance))

    def get_permissions(self):
        if self.action == "create":
            permission_classes = [permissions.AllowAny]
        elif self.action in ("update", "partial_update", "destroy"):
            permission_classes = [permissions.IsAuthenticated, IsOwnerProfile]
        else:
            permission_classes = [permissions.IsAuthenticated]
        return [permission() for permission in permission_classes]


class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Payment.objects.select_related("user", "course", "lesson")
    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_class = PaymentFilter
    ordering_fields = ["payment_date"]
    ordering = ["-payment_date"]
