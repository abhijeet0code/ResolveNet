from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIRequestFactory

from .jwt_authentication import ResolveNetJWTAuthentication, issue_access_token
from .models import RevokedJWT


class ResolveNetJWTAuthenticationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="jwt-user@example.com",
            email="jwt-user@example.com",
            password="not-a-real-password",
        )
        self.factory = APIRequestFactory()
        self.authenticator = ResolveNetJWTAuthentication()

    def request_with_token(self, token):
        return self.factory.get("/", HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_issued_access_jwt_authenticates_the_user(self):
        token, claims = issue_access_token(self.user)
        authenticated = self.authenticator.authenticate(self.request_with_token(token))
        self.assertEqual(authenticated[0], self.user)
        self.assertEqual(authenticated[1]["jti"], claims["jti"])

    def test_revoked_access_jwt_is_rejected(self):
        token, claims = issue_access_token(self.user)
        RevokedJWT.objects.create(
            jti=claims["jti"],
            user=self.user,
            expires_at=claims["exp"],
        )
        with self.assertRaises(AuthenticationFailed):
            self.authenticator.authenticate(self.request_with_token(token))

    def test_expired_first_party_jwt_is_rejected_without_supabase_fallback(self):
        now = datetime.now(timezone.utc)
        token = jwt.encode(
            {
                "iss": settings.JWT_ISSUER,
                "sub": str(self.user.pk),
                "iat": now - timedelta(minutes=5),
                "exp": now - timedelta(minutes=1),
                "jti": "expired-jti",
                "token_type": "access",
            },
            settings.SECRET_KEY,
            algorithm="HS256",
        )
        with self.assertRaises(AuthenticationFailed):
            self.authenticator.authenticate(self.request_with_token(token))

    def test_disabled_account_cannot_use_a_valid_jwt(self):
        token, _ = issue_access_token(self.user)
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        with self.assertRaises(AuthenticationFailed):
            self.authenticator.authenticate(self.request_with_token(token))
