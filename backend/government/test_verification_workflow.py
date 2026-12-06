from unittest.mock import patch, MagicMock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.jwt_authentication import issue_access_token
from accounts.models import Profile
from .models import Department, DepartmentMembership, GovernmentVerificationRequest

User = get_user_model()


@override_settings(GOVERNMENT_ADMIN_EMAIL="admin@example.com")
class GovernmentVerificationWorkflowTests(TestCase):
    def setUp(self):
        self.applicant = User.objects.create_user(
            username="official@example.gov.in",
            email="official@example.gov.in",
            password="Strong-Test-Password-2026!",
        )
        self.admin = User.objects.create_superuser(
            username="superadmin",
            email="admin@example.com",
            password="Strong-Test-Password-2026!",
        )
        self.client = APIClient()

    def authenticate(self, user):
        token, _ = issue_access_token(user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def application_data(self):
        return {
            "applicant_name": "Test Government Applicant",
            "department_name": "Municipal Engineering Department",
            "office_address": "Municipal Office, Golghar Road, Gorakhpur",
            "district": "Gorakhpur",
            "state": "Uttar Pradesh",
            "official_email": "official@example.gov.in",
            "phone": "+91 9876543210",
            "designation": "Assistant Engineer",
            "jurisdiction": "Gorakhpur",
            "reason": "Responsible for municipal road maintenance and official complaint coordination.",
            "supporting_document": SimpleUploadedFile(
                "authorisation.pdf",
                b"%PDF-1.4\nResolveNet test authorisation",
                content_type="application/pdf",
            ),
        }

    @patch("government.application_views.send_mail")
    @patch("government.application_views.supabase")
    def test_application_waits_for_super_admin_approval(self, storage, send_mail_mock):
        storage.storage.from_.return_value = MagicMock()
        self.authenticate(self.applicant)
        response = self.client.post(
            "/api/government/apply/",
            self.application_data(),
            format="multipart",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(GovernmentVerificationRequest.objects.count(), 1)
        self.assertFalse(Department.objects.filter(name__iexact="Municipal Engineering Department").exists())
        self.assertFalse(DepartmentMembership.objects.filter(user=self.applicant).exists())

    @patch("government.application_views.supabase")
    def test_super_admin_approval_creates_department_and_membership(self, storage):
        storage.storage.from_.return_value = MagicMock()
        application = GovernmentVerificationRequest.objects.create(
            user=self.applicant,
            department_name="Municipal Engineering Department",
            official_email="official@example.gov.in",
            phone="+91 9876543210",
            designation="Assistant Engineer",
            jurisdiction="Gorakhpur",
            supporting_document_path="applications/1/test.pdf",
        )
        self.authenticate(self.admin)
        response = self.client.post(
            f"/api/government/admin/verification-requests/{application.pk}/approve/",
            {"review_note": "Authorisation checked."},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        application.refresh_from_db()
        self.assertEqual(application.status, GovernmentVerificationRequest.Status.APPROVED)
        department = Department.objects.get(name="Municipal Engineering Department")
        self.assertTrue(DepartmentMembership.objects.filter(
            user=self.applicant, department=department, is_active=True
        ).exists())
        self.assertEqual(self.applicant.profile.role, Profile.Role.OFFICIAL)

    def test_public_profile_does_not_expose_private_contact_fields(self):
        profile = Profile.objects.create(user=self.applicant)
        # Avoid invoking the profile-embedding signal; this test covers public-field exposure only.
        Profile.objects.filter(pk=profile.pk).update(
            username="public-official",
            full_name="Public Official",
            phone="+91 9876543210",
            city="Gorakhpur",
            state="Uttar Pradesh",
        )
        profile.refresh_from_db()
        self.authenticate(self.applicant)
        response = self.client.get(f"/api/auth/profiles/{self.applicant.pk}/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["username"], profile.username)
        self.assertNotIn("email", response.data)
        self.assertNotIn("phone", response.data)

    def test_non_superuser_cannot_read_admin_verification_queue(self):
        self.authenticate(self.applicant)
        response = self.client.get("/api/government/admin/verification-requests/")
        self.assertEqual(response.status_code, 403)

    def test_other_superuser_cannot_read_or_change_verification_requests(self):
        other_admin = User.objects.create_superuser(
            username="otheradmin",
            email="other-admin@example.com",
            password="Strong-Test-Password-2026!",
        )
        self.authenticate(other_admin)
        response = self.client.get("/api/government/admin/verification-requests/")
        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_cannot_submit_application(self):
        response = self.client.post(
            "/api/government/apply/",
            self.application_data(),
            format="multipart",
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(GovernmentVerificationRequest.objects.count(), 0)

    def test_incomplete_application_is_rejected_before_document_upload(self):
        self.authenticate(self.applicant)
        response = self.client.post(
            "/api/government/apply/",
            {"department_name": "Municipal Engineering Department"},
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(GovernmentVerificationRequest.objects.count(), 0)
