from rest_framework.permissions import BasePermission


class IsResolveNetSuperAdmin(BasePermission):
    """Only a Django superuser can approve officials or administer the platform."""

    message = "Only a ResolveNet Super Admin can perform this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.is_superuser)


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
