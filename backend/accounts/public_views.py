from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .jwt_authentication import ResolveNetJWTAuthentication
from .models import Profile
from feedback_main.supabase_storage import get_public_image_url

User = get_user_model()


class PublicProfileView(APIView):
    """Read-only public profile; never exposes email, phone or editable fields."""
    authentication_classes = [ResolveNetJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, user_id):
        user = get_object_or_404(User.objects.filter(is_active=True), pk=user_id)
        profile = Profile.objects.filter(user=user).first()
        if not profile:
            return Response({
                "id": user.pk,
                "username": user.username,
                "full_name": "",
                "bio": "",
                "city": "",
                "state": "",
                "avatar_url": None,
                "is_government_official": user.government_memberships.filter(
                    is_active=True, department__is_active=True
                ).exists(),
                "departments": [],
            })

        memberships = user.government_memberships.filter(
            is_active=True, department__is_active=True
        ).select_related("department")
        return Response({
            "id": user.pk,
            "username": profile.username or user.username,
            "full_name": profile.full_name,
            "bio": profile.bio,
            "city": profile.city,
            "state": profile.state,
            "avatar_url": get_public_image_url(bucket="avatars", path=profile.avatar_path) if profile.avatar_path else None,
            "is_government_official": memberships.exists(),
            "departments": [
                {"name": item.department.name, "designation": item.designation}
                for item in memberships
            ],
            "joined_at": profile.created_at,
        })
