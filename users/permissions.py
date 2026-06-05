from rest_framework.permissions import BasePermission


class IsOwnerProfile(BasePermission):
    message = "Вы можете редактировать только свой профиль."

    def has_object_permission(self, request, view, obj):
        return request.user == obj
