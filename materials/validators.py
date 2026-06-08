from urllib.parse import urlparse

from rest_framework import serializers

ALLOWED_YOUTUBE_HOSTS = ("youtube.com", "www.youtube.com")
YOUTUBE_ERROR_MESSAGE = (
    "Разрешены только ссылки на youtube.com. "
    "Ссылки на сторонние ресурсы не допускаются."
)


def validate_youtube_url(value):
    if not value:
        return value

    parsed = urlparse(value)
    hostname = parsed.netloc.lower()

    if hostname not in ALLOWED_YOUTUBE_HOSTS:
        raise serializers.ValidationError(YOUTUBE_ERROR_MESSAGE)

    return value


class YoutubeLinkValidator:
    requires_context = True

    def __init__(self, field):
        self.field = field

    def __call__(self, attrs, serializer):
        value = attrs.get(self.field)
        if value:
            validate_youtube_url(value)
        return attrs
