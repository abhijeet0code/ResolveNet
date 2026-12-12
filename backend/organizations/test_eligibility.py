from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from accounts.models import Profile
from organizations.models import OrganizationVerificationRequest
from organizations.views import OrganizationApplicationSubmitView


class OrganizationApplicantEligibilityTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()

    def submit(self, user):
        payload = {
            "organization_type": "college",
            "legal_name": "Example College Education Trust",
            "display_name": "Example College",
            "registration_number": "UP-AFF-2026-001",
            "official_website": "https://example.edu",
            "official_email": "office@example.edu",
            "contact_phone": "+91 9876543210",
            "representative_name": "Principal Example",
            "representative_designation": "Principal",
            "address": "12 Institutional Road, Civil Lines",
            "city": "Gorakhpur",
            "state": "Uttar Pradesh",
            "country": "India",
            "verification_data": (
                '{"affiliating_university":"Example State University",'
                '"affiliation_number":"AFF-2026-001"}'
            ),
            "registration_document": SimpleUploadedFile(
                "registration.pdf", b"%PDF-1.7 registration", content_type="application/pdf"
            ),
            "authority_document": SimpleUploadedFile(
                "authority.pdf", b"%PDF-1.7 authority", content_type="application/pdf"
            ),
        }
        request = self.factory.post("/api/organizations/apply/", payload, format="multipart")
        force_authenticate(request, user=user)
        return OrganizationApplicationSubmitView.as_view()(request)

    def test_account_without_profile_cannot_apply(self):
        user = User.objects.create_user(
            username="no-profile@example.com",
            email="no-profile@example.com",
            password="Strong-Test-Password-2026!",
        )
        response = self.submit(user)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(OrganizationVerificationRequest.objects.exists())

    def test_citizen_student_and_other_occupations_cannot_apply(self):
        for occupation in (
            Profile.Occupation.CITIZEN,
            Profile.Occupation.STUDENT,
            Profile.Occupation.OTHER,
        ):
            with self.subTest(occupation=occupation):
                user = User.objects.create_user(
                    username=f"{occupation}@example.com",
                    email=f"{occupation}@example.com",
                    password="Strong-Test-Password-2026!",
                )
                Profile.objects.create(user=user, occupation=occupation)
                response = self.submit(user)
                self.assertEqual(response.status_code, 403)
        self.assertFalse(OrganizationVerificationRequest.objects.exists())

    @patch("organizations.views.has_configured_superadmin", return_value=True)
    @patch(
        "organizations.views._store_private_file",
        side_effect=[
            "organization-applications/1/registration.pdf",
            "organization-applications/1/authority.pdf",
            "organization-applications/2/registration.pdf",
            "organization-applications/2/authority.pdf",
            "organization-applications/3/registration.pdf",
            "organization-applications/3/authority.pdf",
            "organization-applications/4/registration.pdf",
            "organization-applications/4/authority.pdf",
        ],
    )
    def test_working_professional_government_private_sector_and_self_employed_can_apply(self, _store, _configured):
        for index, occupation in enumerate(
            (
                Profile.Occupation.GOVERNMENT_OFFICIAL,
                Profile.Occupation.WORKING_PROFESSIONAL,
                Profile.Occupation.PRIVATE_SECTOR,
                Profile.Occupation.SELF_EMPLOYED,
            )
        ):
            with self.subTest(occupation=occupation):
                user = User.objects.create_user(
                    username=f"eligible-{index}@example.com",
                    email=f"eligible-{index}@example.com",
                    password="Strong-Test-Password-2026!",
                )
                Profile.objects.create(user=user, occupation=occupation)
                response = self.submit(user)
                self.assertEqual(response.status_code, 201, getattr(response, "data", None))
                self.assertEqual(response.data["status"], "pending")

        self.assertEqual(OrganizationVerificationRequest.objects.count(), 4)
