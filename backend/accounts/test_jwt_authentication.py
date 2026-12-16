from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import jwt
from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIRequestFactory

from .authentication import SupabaseAuthentication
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


class ThirdAdminVerifiedSupabaseProvisioningTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.authenticator = SupabaseAuthentication()

    @patch("accounts.authentication._decode_supabase_access_token")
    def test_verified_third_admin_email_is_promoted_after_supabase_identity_verification(self, decode):
        decode.return_value = {
            "sub": "550e8400-e29b-41d4-a716-446655440000",
            "_verified_supabase_user": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "email": "resolvenet26@gmail.com",
                "email_confirmed_at": "2026-12-16T00:00:00Z",
            },
        }
        request = self.factory.get("/", HTTP_AUTHORIZATION="Bearer verified-supabase-token")

        authenticated = self.authenticator.authenticate(request)

        user = authenticated[0]
        self.assertEqual(user.email, "resolvenet26@gmail.com")
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)

    @patch("accounts.authentication._decode_supabase_access_token")
    def test_unverified_third_admin_email_is_not_provisioned(self, decode):
        decode.return_value = {
            "sub": "550e8400-e29b-41d4-a716-446655440001",
            "_verified_supabase_user": {
                "id": "550e8400-e29b-41d4-a716-446655440001",
                "email": "resolvenet26@gmail.com",
                "email_confirmed_at": None,
                "confirmed_at": None,
            },
        }
        request = self.factory.get("/", HTTP_AUTHORIZATION="Bearer unverified-supabase-token")

        with self.assertRaises(AuthenticationFailed):
            self.authenticator.authenticate(request)

        self.assertFalse(User.objects.filter(email="resolvenet26@gmail.com").exists())
