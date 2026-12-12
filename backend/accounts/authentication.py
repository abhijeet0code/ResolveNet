from functools import lru_cache

import jwt
import requests

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from .models import Profile
from government.permissions import RESOLVENET_SUPERADMIN_EMAILS

User = get_user_model()
SUPABASE_JWT_ALGORITHMS = ("ES256", "RS256")


@lru_cache(maxsize=4)
def _jwks_client(jwks_url):
    # Cache signing keys for one hour: normal API requests do not contact Supabase.
    return jwt.PyJWKClient(
        jwks_url,
        cache_keys=True,
        lifespan=3600,
        timeout=3,
    )


def _decode_supabase_access_token(token):
    issuer = f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1"
    try:
        header = jwt.get_unverified_header(token)
        algorithm = header.get("alg")
        if algorithm == "HS256":
            if not settings.SUPABASE_JWT_SECRET:
                # Backward-compatible verification for legacy projects. Configure
                # SUPABASE_JWT_SECRET server-side to remove this remote round-trip.
                response = requests.get(
                    f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/user",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "apikey": settings.SUPABASE_PUBLISHABLE_KEY,
                    },
                    timeout=3,
                )
                response.raise_for_status()
                supabase_user = response.json()
                return {
                    "sub": supabase_user.get("id"),
                    "email": supabase_user.get("email"),
                    "iss": issuer,
                    "aud": "authenticated",
                    "_verified_supabase_user": supabase_user,
                }
            return jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET,
                algorithms=["HS256"],
                issuer=issuer,
                audience="authenticated",
                options={"require": ["exp", "iat", "sub", "iss", "aud"]},
            )
        if algorithm not in SUPABASE_JWT_ALGORITHMS:
            raise AuthenticationFailed("Unsupported Supabase JWT signing algorithm.")
        jwks_url = f"{issuer}/.well-known/jwks.json"
        signing_key = _jwks_client(jwks_url).get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=list(SUPABASE_JWT_ALGORITHMS),
            issuer=issuer,
            audience="authenticated",
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except AuthenticationFailed:
        raise
    except (jwt.InvalidTokenError, jwt.PyJWKClientError, requests.RequestException, ValueError):
        raise AuthenticationFailed("Invalid or expired Supabase access token.")


class SupabaseAuthentication(BaseAuthentication):
    """
    Verify Supabase JWTs locally using cached asymmetric JWKS keys.

    The Supabase user endpoint is used only once for an identity that has not
    yet been linked locally. Subsequent API requests are verified offline.
    """

    def authenticate(self, request):
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            return None

        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise AuthenticationFailed("Use Authorization: Bearer <access-token>.")

        claims = _decode_supabase_access_token(parts[1])
        subject = claims.get("sub")
        if not subject:
            raise AuthenticationFailed("The authenticated identity is incomplete.")

        profile = (
            Profile.objects.filter(supabase_uid=subject)
            .select_related("user")
            .first()
        )

        if profile:
            user = profile.user
        else:
            # First login only: verify the email-confirmation state with Supabase
            # before linking/creating a local account. Never trust an unverified
            # email claim to attach an existing account.
            supabase_user = claims.get("_verified_supabase_user")
            if supabase_user is None:
                try:
                    response = requests.get(
                        f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/user",
                        headers={
                            "Authorization": f"Bearer {parts[1]}",
                            "apikey": settings.SUPABASE_PUBLISHABLE_KEY,
                        },
                        timeout=3,
                    )
                    response.raise_for_status()
                    supabase_user = response.json()
                except (requests.RequestException, ValueError):
                    raise AuthenticationFailed("Unable to verify this Supabase identity.")

            email = (supabase_user.get("email") or "").strip().lower()
            verified = bool(
                supabase_user.get("email_confirmed_at")
                or supabase_user.get("confirmed_at")
            )
            if str(supabase_user.get("id")) != str(subject) or not email or not verified:
                raise AuthenticationFailed("A verified Supabase identity is required.")

            with transaction.atomic():
                profile = (
                    Profile.objects.select_for_update()
                    .filter(supabase_uid=subject)
                    .select_related("user")
                    .first()
                )
                if profile:
                    user = profile.user
                else:
                    user = User.objects.select_for_update().filter(
                        email__iexact=email
                    ).first()
                    if user is None:
                        user = User.objects.create_user(username=subject, email=email)
                    profile, _ = Profile.objects.get_or_create(user=user)
                    if profile.supabase_uid and str(profile.supabase_uid) != str(subject):
                        raise AuthenticationFailed(
                            "This local account is already linked to another identity."
                        )
                    profile.supabase_uid = subject
                    profile.save(update_fields=["supabase_uid", "updated_at"])

        if not user.is_active:
            raise AuthenticationFailed("This account is disabled.")

        email = (user.email or "").strip().lower()
        if email in RESOLVENET_SUPERADMIN_EMAILS and (
            not user.is_staff or not user.is_superuser
        ):
            user.is_staff = True
            user.is_superuser = True
            user.save(update_fields=["is_staff", "is_superuser"])

        # Return only verified claims from the signed token; no remote user lookup.
        return (user, claims)
