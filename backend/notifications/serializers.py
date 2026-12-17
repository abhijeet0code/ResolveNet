from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()
    actor_avatar = serializers.SerializerMethodField()
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = (
            "id", "event_type", "message", "target_url", "metadata",
            "created_at", "read_at", "is_read", "actor_name", "actor_avatar",
        )
        read_only_fields = fields

    def get_is_read(self, obj):
        return obj.read_at is not None

    def get_actor_name(self, obj):
        if not obj.actor_id:
            return "ResolveNet"
        profile = getattr(obj.actor, "profile", None)
        return (
            getattr(profile, "full_name", "")
            or getattr(obj.actor, "username", "")
            or "A member"
        )

    def get_actor_avatar(self, obj):
        if not obj.actor_id:
            return ""
        profile = getattr(obj.actor, "profile", None)
        return getattr(profile, "avatar_url", "") or ""
