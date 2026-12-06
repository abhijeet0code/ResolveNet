from django.contrib.auth import get_user_model
from rest_framework.permissions import BasePermission


User = get_user_model()


def is_the_only_active_superuser(user):
    """
    ResolveNet has exactly one application-level administrator.

    Government approval is enabled only when the requester is an active
    Django superuser/staff user AND there is exactly one active superuser
    account in the database. If another superuser is created, access fails
    closed until the extra account is disabled or demoted.
    """
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if not user.is_superuser or not user.is_staff:
        return False
    return User.objects.filter(is_active=True, is_superuser=True, is_staff=True).count() == 1


class IsResolveNetSuperAdmin(BasePermission):
    """Only the single active Django Super Admin can review applications."""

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
