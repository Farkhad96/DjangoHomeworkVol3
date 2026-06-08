from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, permissions, response, status, views, viewsets

from materials.models import Course, Lesson, Subscription
from materials.paginators import MaterialsPagination
from materials.services import should_send_course_notification, trigger_course_update_notification
from materials.permissions import (
    IsNotModerator,
    IsOwner,
    IsOwnerOrModerator,
    is_moderator,
)
from materials.serializers import CourseSerializer, LessonSerializer


@extend_schema_view(
    list=extend_schema(
        tags=["Курсы"],
        summary="Список курсов",
        parameters=[
            OpenApiParameter("page", int, description="Номер страницы"),
            OpenApiParameter("page_size", int, description="Количество на странице"),
        ],
    ),
    retrieve=extend_schema(tags=["Курсы"], summary="Детали курса"),
    create=extend_schema(tags=["Курсы"], summary="Создание курса"),
    update=extend_schema(tags=["Курсы"], summary="Обновление курса"),
    partial_update=extend_schema(tags=["Курсы"], summary="Частичное обновление курса"),
    destroy=extend_schema(tags=["Курсы"], summary="Удаление курса"),
)
class CourseViewSet(viewsets.ModelViewSet):
    serializer_class = CourseSerializer
    pagination_class = MaterialsPagination

    def get_queryset(self):
        queryset = Course.objects.prefetch_related("lessons")
        if is_moderator(self.request.user):
            return queryset
        return queryset.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def perform_update(self, serializer):
        instance = serializer.instance
        notify = should_send_course_notification(instance)
        course = serializer.save()
        if notify:
            trigger_course_update_notification(course)

    def get_permissions(self):
        if self.action == "create":
            permission_classes = [permissions.IsAuthenticated, IsNotModerator]
        elif self.action == "destroy":
            permission_classes = [permissions.IsAuthenticated, IsOwner]
        elif self.action in ("update", "partial_update", "retrieve"):
            permission_classes = [permissions.IsAuthenticated, IsOwnerOrModerator]
        else:
            permission_classes = [permissions.IsAuthenticated]
        return [permission() for permission in permission_classes]


@extend_schema(
    tags=["Уроки"],
    summary="Список и создание уроков",
    parameters=[
        OpenApiParameter("page", int, description="Номер страницы"),
        OpenApiParameter("page_size", int, description="Количество на странице"),
    ],
)
class LessonListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = LessonSerializer
    pagination_class = MaterialsPagination

    def get_queryset(self):
        queryset = Lesson.objects.select_related("course", "owner")
        if is_moderator(self.request.user):
            return queryset
        return queryset.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsNotModerator()]
        return [permissions.IsAuthenticated()]


@extend_schema(
    tags=["Уроки"],
    summary="Получение, обновление и удаление урока",
)
class LessonRetrieveUpdateDestroyAPIView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = LessonSerializer

    def get_queryset(self):
        queryset = Lesson.objects.select_related("course", "owner")
        if is_moderator(self.request.user):
            return queryset
        return queryset.filter(owner=self.request.user)

    def perform_update(self, serializer):
        lesson = serializer.instance
        course = lesson.course
        notify = should_send_course_notification(course)
        serializer.save()
        if notify:
            trigger_course_update_notification(course)

    def get_permissions(self):
        if self.request.method == "DELETE":
            return [permissions.IsAuthenticated(), IsOwner()]
        return [permissions.IsAuthenticated(), IsOwnerOrModerator()]


@extend_schema(
    tags=["Подписки"],
    summary="Подписка/отписка на курс",
    description="Переключает подписку текущего пользователя на курс.",
    request={
        "application/json": {
            "type": "object",
            "properties": {"course_id": {"type": "integer"}},
            "required": ["course_id"],
        }
    },
    responses={
        200: {
            "type": "object",
            "properties": {"message": {"type": "string"}},
        }
    },
)
class CourseSubscriptionAPIView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        course_id = request.data.get("course_id")
        if not course_id:
            return response.Response(
                {"course_id": ["Обязательное поле."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        course_item = get_object_or_404(Course, pk=course_id)
        subs_item = Subscription.objects.filter(user=request.user, course=course_item)

        if subs_item.exists():
            subs_item.delete()
            message = "подписка удалена"
        else:
            Subscription.objects.create(user=request.user, course=course_item)
            message = "подписка добавлена"

        return response.Response({"message": message})
