from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.jwt_authentication import issue_access_token
from accounts.models import Profile
from organizations.models import Organization, OrganizationMembership
from django.utils import timezone

from government.models import (
    Department,
    DepartmentMembership,
    GovernmentVerificationRequest,
)


User = get_user_model()


class PublicGovernmentVerificationFlagTests(TestCase):
    """The public badge flag must reflect approved, active server-side membership only."""

    def setUp(self):
        self.client = APIClient()
        self.pending_applicant = User.objects.create_user(
            username="pending-official",
            email="pending@example.gov.in",
            password="Strong-Test-Password-2026!",
        )
        Profile.objects.create(
            user=self.pending_applicant,
            occupation=Profile.Occupation.GOVERNMENT_OFFICIAL,
        )
        GovernmentVerificationRequest.objects.create(
            user=self.pending_applicant,
            department_name="Pending Department",
            official_email="pending@example.gov.in",
            phone="+91 9876543210",
            designation="Applicant",
            status=GovernmentVerificationRequest.Status.PENDING,
        )
        self.regular_user = User.objects.create_user(
            username="regular-citizen",
            email="citizen@example.com",
            password="Strong-Test-Password-2026!",
        )
        self.department = Department.objects.create(
            name="Verified Department",
            slug="verified-department",
            is_active=True,
        )

    def profile_flag(self, user):
        token, _ = issue_access_token(user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    
        url = f"/api/auth/profiles/{user.pk}/"
        response = self.client.get(url, follow=False)
    
        print("\n========== PROFILE API DEBUG ==========")
        print("REQUEST URL:", url)
        print("STATUS:", response.status_code)
        print("REDIRECT LOCATION:", response.get("Location"))
        print("RESPONSE CONTENT:", response.content[:1000])
        print("=======================================\n")
    
        self.assertEqual(response.status_code, 200)
    
        return response.data["is_government_official"]
    def test_pending_applicant_is_not_marked_verified(self):
        self.assertFalse(self.profile_flag(self.pending_applicant))

    def test_regular_user_is_not_marked_verified(self):
        self.assertFalse(self.profile_flag(self.regular_user))

    def test_active_membership_in_active_department_is_verified(self):
        DepartmentMembership.objects.create(
            user=self.pending_applicant,
            department=self.department,
            designation="Engineer",
            is_active=True,
        )
        self.assertTrue(self.profile_flag(self.pending_applicant))

    def test_inactive_membership_is_not_verified(self):
        DepartmentMembership.objects.create(
            user=self.pending_applicant,
            department=self.department,
            designation="Engineer",
            is_active=False,
        )
        self.assertFalse(self.profile_flag(self.pending_applicant))

    def test_membership_in_inactive_department_is_not_verified(self):
        inactive_department = Department.objects.create(
            name="Inactive Department",
            slug="inactive-department",
            is_active=False,
        )
        DepartmentMembership.objects.create(
            user=self.pending_applicant,
            department=inactive_department,
            designation="Engineer",
            is_active=True,
        )
        self.assertFalse(self.profile_flag(self.pending_applicant))


class PublicProfileAnonymousAccessTests(TestCase):
    def test_public_profile_is_readable_without_auth_and_does_not_expose_email(self):
        user = User.objects.create_user(
            username="public-organization-representative",
            email="private-contact@example.edu",
            password="Strong-Test-Password-2026!",
        )
        Profile.objects.create(user=user, full_name="Representative Name")
        organization = Organization.objects.create(
            organization_type=Organization.Type.COLLEGE,
            legal_name="Public College Trust",
            display_name="Public College",
            address="10 College Road",
            city="Gorakhpur",
            state="Uttar Pradesh",
            verified_at=timezone.now(),
            is_verified=True,
        )
        OrganizationMembership.objects.create(
            organization=organization,
            user=user,
            designation="Principal",
            is_active=True,
        )
        response = APIClient().get(f"/api/auth/profiles/{user.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("email", response.data)
        self.assertEqual(response.data["username"], user.username)
