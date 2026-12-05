from django.contrib import admin

from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    # Role is set only by the audited Super Admin verification workflow.
    list_display = ("username", "full_name", "city", "state", "role")
    list_filter = ("role",)
    search_fields = ("username", "full_name", "user__email")
    readonly_fields = ("role", "supabase_uid")
    exclude = ("embedding",)