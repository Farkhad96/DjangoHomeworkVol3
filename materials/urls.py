from django.urls import path

from materials.views import (
    CourseSubscriptionAPIView,
    LessonListCreateAPIView,
    LessonRetrieveUpdateDestroyAPIView,
)

urlpatterns = [
    path(
        "courses/subscription/",
        CourseSubscriptionAPIView.as_view(),
        name="course-subscription",
    ),
    path("lessons/", LessonListCreateAPIView.as_view(), name="lesson-list-create"),
    path(
        "lessons/<int:pk>/",
        LessonRetrieveUpdateDestroyAPIView.as_view(),
        name="lesson-detail",
    ),
]
