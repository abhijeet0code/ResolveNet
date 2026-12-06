from django.conf import settings
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

from .models import Profile

User = get_user_model()


class DesignatedAdminUserViewOnly(UserAdmin):
    """No superuser can create/promote accounts through the Django Admin UI."""

    def _is_designated_admin(self, request):
        configured_email = (getattr(settings, "GOVERNMENT_ADMIN_EMAIL", "") or "").strip().casefold()
        user = request.user
        return bool(
            user
            and user.is_active
            and user.is_staff
            and user.is_superuser
            and configured_email
            and (user.email or "").strip().casefold() == configured_email
            and User.objects.filter(
                is_active=True,
                is_superuser=True,
                email__iexact=configured_email,
            ).count() == 1
        )

    def has_module_permission(self, request):
        return self._is_designated_admin(request)

    def has_view_permission(self, request, obj=None):
        return self._is_designated_admin(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# The default Django UserAdmin allows superusers to create/promote other users.
# Replace it with a read-only view so government verification authority cannot
# be reassigned through the application admin interface.
try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass
admin.site.register(User, DesignatedAdminUserViewOnly)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    # Role is set only by the audited Super Admin verification workflow.
    list_display = ("username", "full_name", "city", "state", "role")
    list_filter = ("role",)
    search_fields = ("username", "full_name", "user__email")
    readonly_fields = ("role", "supabase_uid")
    exclude = ("embedding",)

    def has_module_permission(self, request):
        return DesignatedAdminUserViewOnly._is_designated_admin(self, request)

    def has_view_permission(self, request, obj=None):
        return DesignatedAdminUserViewOnly._is_designated_admin(self, request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
