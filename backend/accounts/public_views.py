from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .jwt_authentication import ResolveNetJWTAuthentication
from .models import Profile
from feedback_main.supabase_storage import get_public_image_url
from posts.models import Post
from posts.serializers import PostSerializer
from government.models import GovernmentCollaboration, PostDepartmentAssignment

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
                "departments": [
                    {"id": item.department_id, "name": item.department.name,
                     "designation": item.designation, "jurisdiction": item.department.jurisdiction}
                    for item in user.government_memberships.filter(is_active=True, department__is_active=True).select_related("department")
                ],
                "tagged_posts": [],
                "collaborations": [],
            })

        memberships = user.government_memberships.filter(
            is_active=True, department__is_active=True
        ).select_related("department")
        is_verified_official = memberships.exists()
        tagged_posts = Post.objects.filter(
            department_assignments__department__memberships__user=user,
            department_assignments__department__memberships__is_active=True,
            department_assignments__department__is_active=True,
            status=Post.Status.PUBLISHED,
        ).distinct().select_related("author__profile").prefetch_related("media")
        collaborations = GovernmentCollaboration.objects.filter(
            department__memberships__user=user,
            department__memberships__is_active=True,
            department__is_active=True,
            status__in=["accepted", "planning", "implementation", "completed"],
            post__status=Post.Status.PUBLISHED,
        ).select_related("department", "post", "suggestion").order_by("-created_at")
        return Response({
            "id": user.pk,
            "username": profile.username or user.username,
            "full_name": profile.full_name,
            "bio": profile.bio,
            "city": profile.city,
            "state": profile.state,
            "avatar_url": get_public_image_url(bucket="avatars", path=profile.avatar_path) if profile.avatar_path else None,
            "is_government_official": is_verified_official,
            "departments": [
                {"id": item.department_id, "name": item.department.name, "designation": item.designation,
                 "jurisdiction": item.department.jurisdiction}
                for item in memberships
            ],
            "tagged_posts": PostSerializer(tagged_posts, many=True, context={"request": request}).data if is_verified_official else [],
            "collaborations": [
                {"id": str(item.id), "post": PostSerializer(item.post, context={"request": request}).data,
                 "suggestion": ({"id": str(item.suggestion_id), "title": item.suggestion.title or item.suggestion.text,
                                 "description": item.suggestion.description or item.suggestion.text}
                                if item.suggestion_id else None),
                 "department_name": item.department.name,
                 "department_jurisdiction": item.department.jurisdiction,
                 "title": item.title, "description": item.description}
                for item in collaborations
            ] if is_verified_official else [],
            "joined_at": profile.created_at,
        })
