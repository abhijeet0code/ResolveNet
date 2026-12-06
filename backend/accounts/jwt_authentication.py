import uuid
from datetime import datetime, timedelta, timezone as datetime_timezone

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from .models import RevokedJWT
from .authentication import SupabaseAuthentication

User = get_user_model()


def issue_access_token(user):
    """Issue a short-lived first-party JWT for password-based ResolveNet login."""
    now = datetime.now(datetime_timezone.utc)
    expires_at = now + timedelta(minutes=20)
    claims = {
        "iss": settings.JWT_ISSUER,
        "sub": str(user.pk),
        "iat": now,
        "exp": expires_at,
        "jti": str(uuid.uuid4()),
        "token_type": "access",
    }
    token = jwt.encode(claims, settings.SECRET_KEY, algorithm="HS256")
    return token, claims


class ResolveNetJWTAuthentication(BaseAuthentication):
    """
    Accept either a first-party ResolveNet JWT or a Supabase access JWT.
    First-party tokens are locally verified and checked against the revocation table.
    Supabase tokens are verified by Supabase Auth's /user endpoint.
    """

    def authenticate_header(self, request):
        return "Bearer"

    def authenticate(self, request):
        header = request.headers.get("Authorization")
        if not header:
            return None
        parts = header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise AuthenticationFailed("Use Authorization: Bearer <JWT>.")

        token = parts[1]
        # Inspect only the issuer to choose the verifier. This unverified value
        # never authenticates the request; the selected verifier still checks signature.
        try:
            unverified = jwt.decode(token, options={"verify_signature": False})
        except jwt.InvalidTokenError:
            raise AuthenticationFailed("Malformed access token.")

        if unverified.get("iss") == settings.JWT_ISSUER:
            try:
                claims = jwt.decode(
                    token,
                    settings.SECRET_KEY,
                    algorithms=["HS256"],
                    issuer=settings.JWT_ISSUER,
                    options={"require": ["exp", "iat", "sub", "jti", "token_type"]},
                )
            except jwt.InvalidTokenError:
                raise AuthenticationFailed("Invalid or expired ResolveNet access token.")
        else:
            # Google/Supabase login tokens are signed by Supabase, not this app.
            return SupabaseAuthentication().authenticate(request)

        if claims.get("token_type") != "access":
            raise AuthenticationFailed("Unsupported JWT token type.")
        if RevokedJWT.objects.filter(jti=claims["jti"], expires_at__gt=timezone.now()).exists():
            raise AuthenticationFailed("This access token has been revoked.")

        try:
            user = User.objects.get(pk=claims["sub"], is_active=True)
        except (User.DoesNotExist, ValueError):
            raise AuthenticationFailed("The account for this token is unavailable.")

        return user, claims
