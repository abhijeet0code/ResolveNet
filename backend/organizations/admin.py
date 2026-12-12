from django.contrib import admin

from government.permissions import is_resolvenet_superadmin
from .models import Organization, OrganizationMembership, OrganizationVerificationRequest


class DesignatedOrganizationAdminMixin:
    def _is_designated_admin(self, request):
        return is_resolvenet_superadmin(request.user)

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


@admin.register(OrganizationVerificationRequest)
class OrganizationVerificationRequestAdmin(DesignatedOrganizationAdminMixin, admin.ModelAdmin):
    list_display = ("display_name", "organization_type", "applicant", "official_email", "status", "created_at")
    list_filter = ("organization_type", "status", "country", "state")
    search_fields = ("display_name", "legal_name", "official_email", "applicant__email", "registration_number")
    readonly_fields = tuple(field.name for field in OrganizationVerificationRequest._meta.fields)


@admin.register(Organization)
class OrganizationAdmin(DesignatedOrganizationAdminMixin, admin.ModelAdmin):
    list_display = ("display_name", "organization_type", "city", "state", "is_verified", "is_active")
    list_filter = ("organization_type", "is_verified", "is_active", "state")
    search_fields = ("display_name", "legal_name", "registration_number")
    readonly_fields = tuple(field.name for field in Organization._meta.fields)


@admin.register(OrganizationMembership)
class OrganizationMembershipAdmin(DesignatedOrganizationAdminMixin, admin.ModelAdmin):
    list_display = ("organization", "user", "designation", "is_primary_contact", "is_active")
    list_filter = ("organization__organization_type", "is_primary_contact", "is_active")
    search_fields = ("organization__display_name", "user__email")
    readonly_fields = tuple(field.name for field in OrganizationMembership._meta.fields)
