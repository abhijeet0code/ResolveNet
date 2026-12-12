from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import Profile
from accounts.serializers import ProfileSerializer


User = get_user_model()


class ProfileOccupationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="profile-user",
            email="profile-user@example.com",
            password="Strong-Test-Password-2026!",
        )
        self.profile = Profile.objects.create(user=self.user)

    def test_occupation_is_saved_as_profile_data(self):
        serializer = ProfileSerializer(
            self.profile,
            data={"occupation": Profile.Occupation.GOVERNMENT_OFFICIAL},
            partial=True,
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        profile = serializer.save()
        self.assertEqual(profile.occupation, Profile.Occupation.GOVERNMENT_OFFICIAL)

    def test_self_declared_government_occupation_does_not_grant_official_role(self):
        serializer = ProfileSerializer(
            self.profile,
            data={
                "occupation": Profile.Occupation.GOVERNMENT_OFFICIAL,
                "role": Profile.Role.OFFICIAL,
            },
            partial=True,
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        profile = serializer.save()
        self.assertEqual(profile.occupation, Profile.Occupation.GOVERNMENT_OFFICIAL)
        self.assertEqual(profile.role, Profile.Role.CITIZEN)

    def test_invalid_occupation_is_rejected(self):
        serializer = ProfileSerializer(
            self.profile,
            data={"occupation": "fake_government_official"},
            partial=True,
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("occupation", serializer.errors)


from unittest.mock import Mock, patch

from rest_framework.test import APIRequestFactory

from accounts.authentication import SupabaseAuthentication


class DesignatedSupabaseAdminProvisioningTests(TestCase):
    @patch("accounts.authentication._decode_supabase_access_token")
    @patch("accounts.authentication.requests.get")
    def test_verified_allowlisted_google_identity_is_provisioned_as_superuser(self, mock_get, mock_decode):
        user = User.objects.create_user(
            username="admin-google-user",
            email="abhijeetsingh0code@gmail.com",
            password="Strong-Test-Password-2026!",
        )
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "id": "00000000-0000-0000-0000-000000000001",
            "email": "abhijeetsingh0code@gmail.com",
            "email_confirmed_at": "2026-12-06T00:00:00Z",
        }
        mock_get.return_value = response
        mock_decode.return_value = {"sub": "00000000-0000-0000-0000-000000000001", "iss": "https://example.supabase.co/auth/v1", "aud": "authenticated"}

        request = APIRequestFactory().get(
            "/",
            HTTP_AUTHORIZATION="Bearer verified-supabase-token",
        )
        authenticated_user, _ = SupabaseAuthentication().authenticate(request)

        user.refresh_from_db()
        self.assertEqual(authenticated_user.pk, user.pk)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)

    @patch("accounts.authentication._decode_supabase_access_token")
    @patch("accounts.authentication.requests.get")
    def test_non_allowlisted_supabase_identity_is_not_promoted(self, mock_get, mock_decode):
        user = User.objects.create_user(
            username="ordinary-google-user",
            email="ordinary@example.com",
            password="Strong-Test-Password-2026!",
        )
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "id": "00000000-0000-0000-0000-000000000002",
            "email": "ordinary@example.com",
            "email_confirmed_at": "2026-12-06T00:00:00Z",
        }
        mock_get.return_value = response
        mock_decode.return_value = {"sub": "00000000-0000-0000-0000-000000000002", "iss": "https://example.supabase.co/auth/v1", "aud": "authenticated"}

        request = APIRequestFactory().get(
            "/",
            HTTP_AUTHORIZATION="Bearer verified-supabase-token",
        )
        SupabaseAuthentication().authenticate(request)

        user.refresh_from_db()
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)


class CachedSupabaseAuthenticationTests(TestCase):
    @patch("accounts.authentication.requests.get")
    @patch("accounts.authentication._decode_supabase_access_token")
    def test_linked_identity_authenticates_without_network_request(self, mock_decode, mock_get):
        user = User.objects.create_user(
            username="cached-supabase-user",
            email="cached@example.com",
            password="Strong-Test-Password-2026!",
        )
        Profile.objects.create(
            user=user,
            supabase_uid="00000000-0000-0000-0000-000000000003",
        )
        mock_decode.return_value = {
            "sub": "00000000-0000-0000-0000-000000000003",
            "iss": "https://example.supabase.co/auth/v1",
            "aud": "authenticated",
        }
        request = APIRequestFactory().get(
            "/", HTTP_AUTHORIZATION="Bearer locally-verifiable-token"
        )

        authenticated_user, claims = SupabaseAuthentication().authenticate(request)

        self.assertEqual(authenticated_user, user)
        self.assertEqual(claims["sub"], "00000000-0000-0000-0000-000000000003")
        mock_get.assert_not_called()
