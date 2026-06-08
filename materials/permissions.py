from rest_framework.permissions import BasePermission

MODERATORS_GROUP = "moderators"


def is_moderator(user):
    return user.is_authenticated and user.groups.filter(name=MODERATORS_GROUP).exists()


class IsNotModerator(BasePermission):
    message = "Модераторы не могут создавать курсы и уроки."

    def has_permission(self, request, view):
        return not is_moderator(request.user)


class IsOwner(BasePermission):
    message = "Вы можете управлять только своими объектами."

    def has_object_permission(self, request, view, obj):
        return obj.owner == request.user


class IsOwnerOrModerator(BasePermission):
    message = "Нет доступа к этому объекту."

    def has_object_permission(self, request, view, obj):
        if is_moderator(request.user):
            return True
        return obj.owner == request.user
