import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from accounts.models import Profile
from organizations.models import OrganizationVerificationRequest
from organizations.views import (
    AdminOrganizationVerificationQueueView,
    OrganizationApplicationSubmitView,
)


class OrganizationSubmissionToAdminQueueIntegrationTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.admin = User.objects.create_superuser(
            username="designated-admin",
            email="abhijeetsingh2305k@gmail.com",
            password="not-a-real-password",
        )
        self.applicant = User.objects.create_user(
            username="registrar@sample.edu",
            email="registrar@sample.edu",
            password="not-a-real-password",
        )
        Profile.objects.create(
            user=self.applicant,
            occupation=Profile.Occupation.WORKING_PROFESSIONAL,
        )

    @patch("organizations.views.supabase")
    @patch("organizations.views._store_private_file", side_effect=[
        "organization-applications/registration.pdf",
        "organization-applications/authority.pdf",
    ])
    @patch("government.notifications.notify_verification_admins", return_value=True)
    @patch("organizations.views.has_configured_superadmin", return_value=True)
    def test_submitted_university_application_is_visible_in_admin_queue(
        self, _configured, notify, _store, storage
    ):
        payload = {
            "organization_type": "university",
            "legal_name": "Sample University Trust",
            "display_name": "Sample University",
            "registration_number": "UNI-2026-TEST-01",
            "official_website": "https://sample.edu",
            "official_email": "registrar@sample.edu",
            "contact_phone": "+91 9876543210",
            "representative_name": "Sample Registrar",
            "representative_designation": "Registrar",
            "address": "12 University Road, Civil Lines",
            "city": "Gorakhpur",
            "state": "Uttar Pradesh",
            "country": "India",
            "verification_data": json.dumps({
                "recognition_authority": "UGC",
                "recognition_reference": "UGC-TEST-2026-01",
            }),
            "registration_document": SimpleUploadedFile(
                "registration.pdf", b"%PDF-1.7 registration", content_type="application/pdf"
            ),
            "authority_document": SimpleUploadedFile(
                "authority.pdf", b"%PDF-1.7 authority", content_type="application/pdf"
            ),
        }
        submit_request = self.factory.post("/api/organizations/apply/", payload, format="multipart")
        force_authenticate(submit_request, user=self.applicant)

        with self.captureOnCommitCallbacks(execute=True):
            submitted = OrganizationApplicationSubmitView.as_view()(submit_request)

        self.assertEqual(submitted.status_code, 201)
        self.assertEqual(submitted.data["attempt_number"], 1)
        notify.assert_called_once()
        self.assertEqual(
            OrganizationVerificationRequest.objects.filter(applicant=self.applicant).count(),
            1,
        )

        storage.storage.from_.return_value.create_signed_url.side_effect = [
            {"signedURL": "https://storage.example/registration"},
            {"signedURL": "https://storage.example/authority"},
        ]
        queue_request = self.factory.get(
            "/api/organizations/admin/verification-requests/",
            {"status": "pending"},
        )
        force_authenticate(queue_request, user=self.admin)

        queue = AdminOrganizationVerificationQueueView.as_view()(queue_request)

        self.assertEqual(queue.status_code, 200)
        self.assertEqual(len(queue.data), 1)
        self.assertEqual(queue.data[0]["id"], submitted.data["id"])
        self.assertEqual(queue.data[0]["applicant_email"], "registrar@sample.edu")
        self.assertEqual(queue.data[0]["organization_type"], "university")
        self.assertEqual(queue.data[0]["documents"]["registration_document"], "https://storage.example/registration")
        self.assertEqual(queue.data[0]["documents"]["authority_document"], "https://storage.example/authority")
