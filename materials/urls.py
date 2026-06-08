from django.urls import path

from materials.views import (
    LessonListCreateAPIView,
    LessonRetrieveUpdateDestroyAPIView,
)

urlpatterns = [
    path("lessons/", LessonListCreateAPIView.as_view(), name="lesson-list-create"),
    path(
        "lessons/<int:pk>/",
        LessonRetrieveUpdateDestroyAPIView.as_view(),
        name="lesson-detail",
    ),
]
