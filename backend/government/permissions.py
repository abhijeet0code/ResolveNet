from django.contrib.auth import get_user_model
from rest_framework.permissions import BasePermission


User = get_user_model()


def has_single_active_superuser():
    """Check that exactly one active Django superuser/staff account exists."""
    return User.objects.filter(is_active=True, is_superuser=True, is_staff=True).count() == 1


def is_the_only_active_superuser(user):
    """Return true only for the sole active Django superuser/staff account."""
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if not user.is_superuser or not user.is_staff:
        return False
    return has_single_active_superuser()


class IsResolveNetSuperAdmin(BasePermission):
    """Only the one active Django Super Admin can review applications."""

    message = "Only the single ResolveNet Super Admin can perform this action."

    def has_permission(self, request, view):
        return is_the_only_active_superuser(request.user)


class IsVerifiedGovernmentOfficial(BasePermission):
    """Require an active, approved department membership on every request."""

    message = "A verified government department membership is required."

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False
        return user.government_memberships.filter(
            is_active=True, department__is_active=True
        ).exists()
