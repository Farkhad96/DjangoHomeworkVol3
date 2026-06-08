import re

from rest_framework import serializers

from materials.models import Course, Lesson, Subscription
from materials.validators import validate_youtube_url

URL_PATTERN = re.compile(r"https?://[^\s]+")


def validate_text_links(value):
    if not value:
        return value
    for url in URL_PATTERN.findall(value):
        validate_youtube_url(url)
    return value


class LessonSerializer(serializers.ModelSerializer):
    owner = serializers.PrimaryKeyRelatedField(read_only=True)
    video_link = serializers.URLField(validators=[validate_youtube_url])

    class Meta:
        model = Lesson
        fields = [
            "id",
            "owner",
            "course",
            "title",
            "description",
            "preview",
            "video_link",
        ]

    def validate_description(self, value):
        return validate_text_links(value)


class CourseSerializer(serializers.ModelSerializer):
    lessons_count = serializers.SerializerMethodField()
    lessons = LessonSerializer(many=True, read_only=True)
    owner = serializers.PrimaryKeyRelatedField(read_only=True)
    is_subscribed = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = [
            "id",
            "owner",
            "title",
            "preview",
            "description",
            "price",
            "lessons_count",
            "lessons",
            "is_subscribed",
        ]

    def get_lessons_count(self, obj):
        return obj.lessons.count()

    def get_is_subscribed(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return Subscription.objects.filter(user=request.user, course=obj).exists()

    def validate_description(self, value):
        return validate_text_links(value)
