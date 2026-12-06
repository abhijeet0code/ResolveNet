from django.conf import settings
from django.contrib import admin

from .models import (
    Department, GovernmentVerificationRequest, DepartmentMembership,
    PostDepartmentAssignment, ComplaintStatusHistory, GovernmentCollaboration,
    OfficialResponse, DepartmentFollow, OfficialFollow, GovernmentAuditLog,
)


class DesignatedGovernmentAdminMixin:
    """Django Admin access for government records is limited to one configured superuser."""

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


@admin.register(Department)
class DepartmentAdmin(DesignatedGovernmentAdminMixin, admin.ModelAdmin):
    list_display = ("name", "city", "state", "is_active")
    list_filter = ("is_active", "state")
    search_fields = ("name", "city", "state", "slug")
    readonly_fields = tuple(field.name for field in Department._meta.fields)


@admin.register(GovernmentVerificationRequest)
class GovernmentVerificationRequestAdmin(DesignatedGovernmentAdminMixin, admin.ModelAdmin):
    list_display = ("applicant_name", "user", "department_name", "official_email", "designation", "status", "created_at")
    list_filter = ("status", "state", "district")
    search_fields = ("applicant_name", "user__email", "official_email", "department_name", "designation")
    readonly_fields = tuple(field.name for field in GovernmentVerificationRequest._meta.fields)


@admin.register(DepartmentMembership)
class DepartmentMembershipAdmin(DesignatedGovernmentAdminMixin, admin.ModelAdmin):
    list_display = ("user", "department", "designation", "access_level", "is_active")
    list_filter = ("department", "access_level", "is_active")
    search_fields = ("user__email", "department__name")
    readonly_fields = tuple(field.name for field in DepartmentMembership._meta.fields)


@admin.register(PostDepartmentAssignment)
class PostDepartmentAssignmentAdmin(DesignatedGovernmentAdminMixin, admin.ModelAdmin):
    list_display = ("post", "department", "status", "assigned_by", "updated_at")
    list_filter = ("department", "status")
    readonly_fields = tuple(field.name for field in PostDepartmentAssignment._meta.fields)


@admin.register(GovernmentCollaboration)
class GovernmentCollaborationAdmin(DesignatedGovernmentAdminMixin, admin.ModelAdmin):
    list_display = ("title", "department", "status", "created_by", "updated_at")
    list_filter = ("department", "status")
    readonly_fields = tuple(field.name for field in GovernmentCollaboration._meta.fields)


@admin.register(ComplaintStatusHistory)
class ComplaintStatusHistoryAdmin(DesignatedGovernmentAdminMixin, admin.ModelAdmin):
    list_display = ("assignment", "changed_by", "previous_status", "new_status", "created_at")
    list_filter = ("new_status",)
    readonly_fields = tuple(field.name for field in ComplaintStatusHistory._meta.fields)


@admin.register(OfficialResponse)
class OfficialResponseAdmin(DesignatedGovernmentAdminMixin, admin.ModelAdmin):
    list_display = ("assignment", "author", "is_pinned", "created_at")
    readonly_fields = tuple(field.name for field in OfficialResponse._meta.fields)


@admin.register(DepartmentFollow)
class DepartmentFollowAdmin(DesignatedGovernmentAdminMixin, admin.ModelAdmin):
    list_display = ("department", "user", "created_at")
    readonly_fields = tuple(field.name for field in DepartmentFollow._meta.fields)


@admin.register(OfficialFollow)
class OfficialFollowAdmin(DesignatedGovernmentAdminMixin, admin.ModelAdmin):
    list_display = ("official", "follower", "created_at")
    readonly_fields = tuple(field.name for field in OfficialFollow._meta.fields)


@admin.register(GovernmentAuditLog)
class GovernmentAuditLogAdmin(DesignatedGovernmentAdminMixin, admin.ModelAdmin):
    list_display = ("action", "actor", "target_type", "target_id", "created_at")
    list_filter = ("action",)
    search_fields = ("actor__email", "target_id", "action")
    readonly_fields = tuple(field.name for field in GovernmentAuditLog._meta.fields)
