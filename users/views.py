from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import filters, permissions, response, status, views, viewsets
from rest_framework_simplejwt.views import TokenObtainPairView

from materials.models import Course
from users.filters import PaymentFilter
from users.models import Payment
from users.permissions import IsOwnerProfile
from users.serializers import (
    CustomTokenObtainPairSerializer,
    PaymentSerializer,
    StripePaymentCreateSerializer,
    StripePaymentResponseSerializer,
    StripePaymentStatusSerializer,
    UserPublicSerializer,
    UserRegisterSerializer,
    UserSerializer,
)
from users.services.stripe_service import (
    StripeServiceError,
    create_checkout_session,
    create_price,
    create_product,
    retrieve_checkout_session,
)

User = get_user_model()


@extend_schema(
    tags=["Авторизация"],
    summary="Получение JWT-токена",
    description="Возвращает пару access/refresh токенов по email и паролю.",
)
class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


@extend_schema_view(
    list=extend_schema(tags=["Пользователи"], summary="Список пользователей"),
    retrieve=extend_schema(tags=["Пользователи"], summary="Профиль пользователя"),
    create=extend_schema(tags=["Пользователи"], summary="Регистрация пользователя"),
    update=extend_schema(tags=["Пользователи"], summary="Обновление профиля"),
    partial_update=extend_schema(
        tags=["Пользователи"], summary="Частичное обновление профиля"
    ),
    destroy=extend_schema(tags=["Пользователи"], summary="Удаление пользователя"),
)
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


@extend_schema_view(
    list=extend_schema(
        tags=["Платежи"],
        summary="Список платежей",
        parameters=[
            OpenApiParameter("course", int, description="Фильтр по ID курса"),
            OpenApiParameter("lesson", int, description="Фильтр по ID урока"),
            OpenApiParameter(
                "payment_method",
                str,
                description="Фильтр по способу оплаты (cash, transfer, stripe)",
            ),
            OpenApiParameter(
                "ordering",
                str,
                description="Сортировка по дате (payment_date, -payment_date)",
            ),
        ],
    ),
    retrieve=extend_schema(tags=["Платежи"], summary="Детали платежа"),
)
class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Payment.objects.select_related("user", "course", "lesson")
    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_class = PaymentFilter
    ordering_fields = ["payment_date"]
    ordering = ["-payment_date"]


@extend_schema(
    tags=["Платежи"],
    summary="Создание Stripe-платежа",
    description=(
        "Создаёт продукт, цену и сессию в Stripe, сохраняет платёж "
        "и возвращает ссылку на оплату."
    ),
    request=StripePaymentCreateSerializer,
    responses={201: StripePaymentResponseSerializer},
)
class StripePaymentCreateAPIView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        serializer = StripePaymentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        course = get_object_or_404(Course, pk=serializer.validated_data["course_id"])
        if course.price <= 0:
            return response.Response(
                {"course": ["У курса не указана цена для оплаты."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        from django.conf import settings

        try:
            product = create_product(course.title, course.description)
            price = create_price(product["id"], course.price)
            session = create_checkout_session(
                price["id"],
                settings.STRIPE_SUCCESS_URL,
                settings.STRIPE_CANCEL_URL,
            )
        except StripeServiceError as error:
            return response.Response(
                {"detail": error.message},
                status=error.status_code,
            )

        payment = Payment.objects.create(
            user=request.user,
            payment_date=timezone.now(),
            course=course,
            amount=course.price,
            payment_method=Payment.PAYMENT_METHOD_STRIPE,
            stripe_product_id=product["id"],
            stripe_price_id=price["id"],
            stripe_session_id=session["id"],
            payment_url=session["url"] or "",
            stripe_status=Payment.STATUS_PENDING,
        )

        return response.Response(
            StripePaymentResponseSerializer(payment).data,
            status=status.HTTP_201_CREATED,
        )


@extend_schema(
    tags=["Платежи"],
    summary="Проверка статуса Stripe-платежа",
    description="Получает статус сессии из Stripe и синхронизирует с моделью платежа.",
    responses={200: StripePaymentStatusSerializer},
)
class StripePaymentStatusAPIView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        payment = get_object_or_404(Payment, pk=pk, user=request.user)

        if not payment.stripe_session_id:
            return response.Response(
                {"detail": "Платёж не связан со Stripe-сессией."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            session_data = retrieve_checkout_session(payment.stripe_session_id)
        except StripeServiceError as error:
            return response.Response(
                {"detail": error.message},
                status=error.status_code,
            )

        if session_data["payment_status"] == "paid":
            payment.stripe_status = Payment.STATUS_PAID
        elif session_data["status"] in ("expired", "canceled"):
            payment.stripe_status = Payment.STATUS_CANCELED
        payment.save(update_fields=["stripe_status"])

        return response.Response(
            {
                "payment_id": payment.id,
                "stripe_status": payment.stripe_status,
                "session_status": session_data["status"],
                "payment_status": session_data["payment_status"],
            }
        )
