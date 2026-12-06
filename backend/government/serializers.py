from rest_framework import serializers

from .models import (
    Department, GovernmentVerificationRequest, PostDepartmentAssignment,
    GovernmentCollaboration, OfficialResponse,
)


class DepartmentSerializer(serializers.ModelSerializer):
    complaint_count = serializers.IntegerField(read_only=True)
    class Meta:
        model = Department
        fields = ["id", "name", "slug", "description", "official_website", "city", "state", "jurisdiction", "is_active", "complaint_count"]
        read_only_fields = ["id", "is_active", "complaint_count"]


class VerificationRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = GovernmentVerificationRequest
        fields = ["id", "department", "official_email", "designation", "jurisdiction", "reason", "status", "review_note", "created_at"]
        read_only_fields = ["id", "status", "review_note", "created_at"]

    def validate_official_email(self, value):
        return value.strip().lower()


class AdminVerificationSerializer(serializers.Serializer):
    review_note = serializers.CharField(required=False, allow_blank=True, max_length=500)


class AssignmentSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    department_jurisdiction = serializers.CharField(source="department.jurisdiction", read_only=True)
    post_caption = serializers.CharField(source="post.caption", read_only=True)
    class Meta:
        model = PostDepartmentAssignment
        fields = ["id", "post", "post_caption", "department", "department_name", "department_jurisdiction", "status", "created_at", "updated_at"]
        read_only_fields = ["id", "post", "department", "created_at", "updated_at"]


class StatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=PostDepartmentAssignment.Status.choices)
    note = serializers.CharField(required=False, allow_blank=True, max_length=500)


class OfficialResponseSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="assignment.department.name", read_only=True)
    department_jurisdiction = serializers.CharField(source="assignment.department.jurisdiction", read_only=True)
    class Meta:
        model = OfficialResponse
        fields = ["id", "department_name", "department_jurisdiction", "body", "is_pinned", "created_at"]
        read_only_fields = ["id", "department_name", "department_jurisdiction", "is_pinned", "created_at"]


class CollaborationSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    department_jurisdiction = serializers.CharField(source="department.jurisdiction", read_only=True)
    class Meta:
        model = GovernmentCollaboration
        fields = ["id", "department", "department_name", "department_jurisdiction", "post", "suggestion", "title", "description", "status", "created_at", "updated_at"]
        read_only_fields = ["id", "department_name", "status", "created_at", "updated_at"]

    def validate(self, attrs):
        suggestion = attrs.get("suggestion")
        post = attrs.get("post")
        if suggestion and suggestion.post_id != post.id:
            raise serializers.ValidationError({"suggestion": "The selected suggestion must belong to the selected complaint."})
        if suggestion and suggestion.parent_id is not None:
            raise serializers.ValidationError({"suggestion": "Replies cannot be selected for government collaboration."})
        if not attrs.get("title", "").strip() or not attrs.get("description", "").strip():
            raise serializers.ValidationError({"detail": "A collaboration title and description are required."})
        return attrs
