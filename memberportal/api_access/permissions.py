from rest_framework.permissions import BasePermission

from access.models import InterlockAccessGrant


class IsInterlockTrainer(BasePermission):
    """The caller is a trainer on the interlock named in the URL."""

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        return (
            InterlockAccessGrant.trainer_grants_for(request.user)
            .filter(interlock_id=view.kwargs.get("interlock_id"))
            .exists()
        )


class IsAnyInterlockTrainer(BasePermission):
    """The caller is a trainer on at least one interlock."""

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        return InterlockAccessGrant.trainer_grants_for(request.user).exists()
