import requests

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from .models import Profile
from government.permissions import RESOLVENET_SUPERADMIN_EMAILS

User = get_user_model()


class SupabaseAuthentication(BaseAuthentication):
    """
    Validate a Supabase access JWT with Supabase Auth and bind its immutable
    subject to one local account. Never link accounts by an unverified email.
    """

    def authenticate(self, request):
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            return None

        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise AuthenticationFailed("Use Authorization: Bearer <access-token>.")

        token = parts[1]
        try:
            response = requests.get(
                f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/user",
                headers={
                    "Authorization": f"Bearer {token}",
                    "apikey": settings.SUPABASE_PUBLISHABLE_KEY,
                },
                timeout=8,
            )
            response.raise_for_status()
            supabase_user = response.json()
        except requests.RequestException:
            raise AuthenticationFailed("Invalid or expired access token.")
        except ValueError:
            raise AuthenticationFailed("Invalid authentication response.")

        subject = supabase_user.get("id")
        email = (supabase_user.get("email") or "").strip().lower()
        email_confirmed = bool(supabase_user.get("email_confirmed_at") or supabase_user.get("confirmed_at"))

        if not subject or not email:
            raise AuthenticationFailed("The authenticated identity is incomplete.")
        if not email_confirmed:
            raise AuthenticationFailed("Verify your email address before using ResolveNet.")

        # Supabase's verified user endpoint validates the bearer JWT. The immutable
        # subject is the account key; email is used only for a one-time verified link.
        with transaction.atomic():
            profile = Profile.objects.select_for_update().filter(
                supabase_uid=subject
            ).select_related("user").first()

            if profile:
                user = profile.user
                if user.email.lower() != email:
                    user.email = email
                    user.save(update_fields=["email"])
            else:
                user = User.objects.select_for_update().filter(email__iexact=email).first()
                if user is None:
                    user = User.objects.create_user(username=subject, email=email)
                profile, _ = Profile.objects.get_or_create(user=user)
                if profile.supabase_uid and str(profile.supabase_uid) != str(subject):
                    raise AuthenticationFailed("This local account is already linked to another identity.")
                profile.supabase_uid = subject
                profile.save(update_fields=["supabase_uid", "updated_at"])

        if not user.is_active:
            raise AuthenticationFailed("This account is disabled.")

        # These two addresses are the explicitly designated ResolveNet admins.
        # Supabase has already verified the bearer token and confirmed the email;
        # provision Django's admin flags for these exact allowlisted identities.
        if email in RESOLVENET_SUPERADMIN_EMAILS and (
            not user.is_staff or not user.is_superuser
        ):
            user.is_staff = True
            user.is_superuser = True
            user.save(update_fields=["is_staff", "is_superuser"])

        return (user, supabase_user)
