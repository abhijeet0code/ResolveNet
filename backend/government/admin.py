from django.contrib import admin

from .models import (
    Department, GovernmentVerificationRequest, DepartmentMembership,
    PostDepartmentAssignment, ComplaintStatusHistory, GovernmentCollaboration,
    OfficialResponse, DepartmentFollow, OfficialFollow, GovernmentAuditLog,
)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "state", "is_active")
    list_filter = ("is_active", "state")
    search_fields = ("name", "city", "state", "slug")


@admin.register(GovernmentVerificationRequest)
class GovernmentVerificationRequestAdmin(admin.ModelAdmin):
    list_display = ("user", "department", "official_email", "designation", "status", "created_at")
    list_filter = ("status", "department")
    search_fields = ("user__email", "official_email", "designation")
    readonly_fields = ("user", "department", "official_email", "designation", "jurisdiction", "reason", "supporting_document_path", "status", "reviewed_by", "reviewed_at", "created_at")


@admin.register(DepartmentMembership)
class DepartmentMembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "department", "designation", "access_level", "is_active")
    list_filter = ("department", "access_level", "is_active")
    search_fields = ("user__email", "department__name")


@admin.register(PostDepartmentAssignment)
class PostDepartmentAssignmentAdmin(admin.ModelAdmin):
    list_display = ("post", "department", "status", "assigned_by", "updated_at")
    list_filter = ("department", "status")


@admin.register(GovernmentCollaboration)
class GovernmentCollaborationAdmin(admin.ModelAdmin):
    list_display = ("title", "department", "status", "created_by", "updated_at")
    list_filter = ("department", "status")


@admin.register(GovernmentAuditLog)
class GovernmentAuditLogAdmin(admin.ModelAdmin):
    list_display = ("action", "actor", "target_type", "target_id", "created_at")
    list_filter = ("action",)
    search_fields = ("actor__email", "target_id", "action")
    readonly_fields = ("actor", "action", "target_type", "target_id", "metadata", "ip_address", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
