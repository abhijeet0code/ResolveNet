from django.contrib.auth import get_user_model
from rest_framework.permissions import BasePermission


User = get_user_model()

# Government verification is a high-impact administrative action. The exact
# allowlist is provisioned as Django staff/superuser only after Supabase verifies
# the identity and confirms the email. The permission check still requires both flags.
RESOLVENET_SUPERADMIN_EMAILS = frozenset({
    "abhijeetsingh2305k@gmail.com",
    "abhijeetsingh0code@gmail.com",
    "resolvenet26@gmail.com",
})


def has_configured_superadmin():
    """Return whether at least one active, allowlisted Django superuser exists."""
    return User.objects.filter(
        is_active=True,
        is_staff=True,
        is_superuser=True,
        email__in=RESOLVENET_SUPERADMIN_EMAILS,
    ).exists()


def is_resolvenet_superadmin(user):
    """Only explicitly designated ResolveNet Super Admin accounts can review government requests."""
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if not user.is_staff or not user.is_superuser:
        return False
    return (user.email or "").strip().lower() in RESOLVENET_SUPERADMIN_EMAILS


class IsResolveNetSuperAdmin(BasePermission):
    """Restrict government verification review to the two designated admins."""

    message = "Only a designated ResolveNet Super Admin can perform this action."

    def has_permission(self, request, view):
        return is_resolvenet_superadmin(request.user)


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
