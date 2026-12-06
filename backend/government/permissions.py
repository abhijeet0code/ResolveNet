from django.conf import settings
from rest_framework.permissions import BasePermission


class IsResolveNetSuperAdmin(BasePermission):
    """
    Restrict verification decisions to the single configured administrator.
    Both the Django superuser flag and the exact configured admin email must match.
    A missing administrator email fails closed.
    """

    message = "Only the designated ResolveNet Super Admin can perform this action."

    def has_permission(self, request, view):
        user = request.user
        designated_email = (getattr(settings, "GOVERNMENT_ADMIN_EMAIL", "") or "").strip().casefold()
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.is_superuser
            and designated_email
            and (user.email or "").strip().casefold() == designated_email
            and user.__class__.objects.filter(
                is_active=True,
                is_superuser=True,
                email__iexact=designated_email,
            ).count() == 1
        )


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
