from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import AnonRateThrottle
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.conf import settings
import uuid
from .serializers import RegisterSerializer, ProfileSerializer
from rest_framework.permissions import IsAuthenticated
from .jwt_authentication import ResolveNetJWTAuthentication, issue_access_token

from .models import Profile, RevokedJWT
from rest_framework.parsers import FormParser, MultiPartParser
from feedback_main.image_validation import validate_uploaded_image
from feedback_main.supabase_storage import (
    delete_image,
    get_public_image_url,
    upload_image,
)

from .utils import get_embedding
from government.permissions import IsResolveNetSuperAdmin


class RegisterView(generics.CreateAPIView):
    authentication_classes = []
    throttle_classes = [AnonRateThrottle]
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]


class LoginView(APIView):
    authentication_classes = []
    throttle_classes = [AnonRateThrottle]
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        identifier = request.data.get('identifier')
        password = request.data.get('password')

        user_obj = User.objects.filter(username=identifier).first()

        if not user_obj:
            user_obj = User.objects.filter(email=identifier).first()

        if not user_obj:
            profile = Profile.objects.filter(phone=identifier).first()
            user_obj = profile.user if profile else None

        if user_obj:
            user = authenticate(username=user_obj.username, password=password)
            if user:
                token, claims = issue_access_token(user)
                return Response({'token': token, 'token_type': 'Bearer', 'expires_at': claims['exp'], 'username': user.username})

        return Response({'error': 'Invalid credentials'}, status=400)

class LogoutView(APIView):
    authentication_classes = [ResolveNetJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        # Revoke first-party JWTs immediately. Supabase sessions are revoked at Supabase.
        if isinstance(request.auth, dict) and request.auth.get('jti'):
            from datetime import datetime, timezone
            expires_at = datetime.fromtimestamp(request.auth['exp'], tz=timezone.utc)
            RevokedJWT.objects.get_or_create(
                jti=request.auth['jti'],
                defaults={'user': request.user, 'expires_at': expires_at},
            )
        else:
            import requests
            token = request.headers.get('Authorization', '').split(' ', 1)[-1]
            try:
                requests.post(
                    f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/logout",
                    headers={'Authorization': f'Bearer {token}', 'apikey': settings.SUPABASE_PUBLISHABLE_KEY},
                    timeout=8,
                )
            except requests.RequestException:
                pass
        return Response({'message': 'Logged out successfully'}, status=200)


class CurrentUserView(APIView):
    authentication_classes = [ResolveNetJWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = Profile.objects.filter(user=request.user).first()

        data = {
            "id": request.user.id,
            "email": request.user.email,
            "username": request.user.username,
            "profile_complete": bool(profile),
            "is_superuser": request.user.is_superuser,
            "can_review_government_requests": IsResolveNetSuperAdmin().has_permission(request, None),
        }

        # embed the full profile (real username, name, city, avatar, bio...)
        # so the frontend never needs a second call just to show the user's data
        if profile:
            data["profile"] = ProfileSerializer(profile).data

        return Response(data)


class ProfileView(APIView):
    authentication_classes = [ResolveNetJWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            profile = Profile.objects.get(user=request.user)
        except Profile.DoesNotExist:
            return Response(
                {"message": "Profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ProfileSerializer(profile)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        if Profile.objects.filter(user=request.user).exists():
            return Response(
                {"message": "Profile already exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ProfileSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save(user=request.user)
            return Response(
                {
                    "message": "Profile created successfully.",
                    "profile": serializer.data,
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request):
        try:
            profile = Profile.objects.get(user=request.user)
        except Profile.DoesNotExist:
            return Response(
                {"message": "Profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ProfileSerializer(profile, data=request.data, partial=True)

        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    "message": "Profile updated successfully.",
                    "profile": serializer.data,
                },
                status=status.HTTP_200_OK,
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProfileAvatarUploadView(APIView):
    authentication_classes = [ResolveNetJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        image = request.FILES.get("image")
        extension = validate_uploaded_image(image)

        profile = request.user.profile
        old_avatar_path = profile.avatar_path

        new_avatar_path = (
            f"users/{request.user.id}/"
            f"{uuid.uuid4().hex}{extension}"
        )

        upload_image(
            bucket="avatars",
            path=new_avatar_path,
            image=image,
        )

        profile.avatar_path = new_avatar_path
        profile.save(update_fields=["avatar_path", "updated_at"])

        if old_avatar_path:
            try:
                delete_image(bucket="avatars", path=old_avatar_path)
            except Exception:
                pass

        return Response(
            {
                "message": "Profile image updated.",
                "avatar_path": profile.avatar_path,
                "avatar_url": get_public_image_url(
                    bucket="avatars",
                    path=profile.avatar_path,
                ),
            },
            status=status.HTTP_200_OK,
        )