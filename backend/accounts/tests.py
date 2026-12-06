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
