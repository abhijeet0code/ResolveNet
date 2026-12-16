from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from accounts.models import Profile
from .application_views import AdminVerificationQueueView, GovernmentApplicationSubmitView
from .models import Department, GovernmentVerificationRequest
from .permissions import is_resolvenet_superadmin


class ThirdResolveNetAdminAccessTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.admin = User.objects.create_superuser(
            username="resolvenet26@gmail.com",
            email="resolvenet26@gmail.com",
            password="not-a-real-password",
        )
        self.applicant = User.objects.create_user(
            username="government-applicant@example.gov.in",
            email="government-applicant@example.gov.in",
            password="not-a-real-password",
        )
        self.department = Department.objects.create(
            name="Sample District Authority",
            slug="sample-district-authority",
        )
        self.application = GovernmentVerificationRequest.objects.create(
            user=self.applicant,
            department=self.department,
            department_name=self.department.name,
            applicant_name="Sample Officer",
            office_address="District Collectorate, Main Road",
            district="Gorakhpur",
            state="Uttar Pradesh",
            official_email="officer@example.gov.in",
            phone="+91 9876543210",
            designation="District Officer",
            reason="Responsible for coordinating district public service delivery.",
            supporting_document_path="applications/sample/authority.pdf",
        )

    def test_third_designated_admin_is_recognized(self):
        self.assertTrue(is_resolvenet_superadmin(self.admin))

    @patch("government.application_views.supabase")
    def test_third_designated_admin_receives_government_application_in_queue(self, storage):
        storage.storage.from_.return_value.create_signed_url.return_value = {
            "signedURL": "https://storage.example/authority"
        }
        request = self.factory.get("/api/government/admin/verification-requests/", {"status": "pending"})
        force_authenticate(request, user=self.admin)

        response = AdminVerificationQueueView.as_view()(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], self.application.pk)
        self.assertEqual(response.data[0]["email"], "government-applicant@example.gov.in")
        self.assertEqual(response.data[0]["status"], GovernmentVerificationRequest.Status.PENDING)
        self.assertEqual(response.data[0]["document_url"], "https://storage.example/authority")

    def test_allowlisted_email_without_staff_and_superuser_flags_is_not_an_admin(self):
        unprivileged = User.objects.create_user(
            username="unverified-resolvenet26",
            email="resolvenet26@gmail.com",
            password="not-a-real-password",
        )
        self.assertFalse(is_resolvenet_superadmin(unprivileged))

        request = self.factory.get("/api/government/admin/verification-requests/")
        force_authenticate(request, user=unprivileged)
        response = AdminVerificationQueueView.as_view()(request)

        self.assertEqual(response.status_code, 403)


class GovernmentSubmissionToAdminQueueIntegrationTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.admin = User.objects.create_superuser(
            username="resolvenet26@gmail.com",
            email="resolvenet26@gmail.com",
            password="not-a-real-password",
        )
        self.applicant = User.objects.create_user(
            username="district-officer@example.gov.in",
            email="district-officer@example.gov.in",
            password="not-a-real-password",
        )
        Profile.objects.create(
            user=self.applicant,
            occupation=Profile.Occupation.GOVERNMENT_OFFICIAL,
        )

    @patch("government.application_views.supabase")
    @patch("government.application_views._upload_authorisation_document", return_value="applications/sample/authority.pdf")
    @patch("government.notifications.notify_verification_admins", return_value=True)
    @patch("government.application_views.has_configured_superadmin", return_value=True)
    def test_submitted_government_application_is_visible_to_third_admin(
        self, _configured, notify, _upload, storage
    ):
        payload = {
            "department_name": "Sample District Disaster Management Authority",
            "applicant_name": "Sample District Officer",
            "office_address": "District Collectorate, Main Road, Gorakhpur",
            "district": "Gorakhpur",
            "state": "Uttar Pradesh",
            "official_email": "officer@example.gov.in",
            "phone": "+91 9876543210",
            "designation": "District Officer",
            "jurisdiction": "Gorakhpur District",
            "reason": "I coordinate district disaster response and public complaint resolution.",
            "supporting_document": SimpleUploadedFile(
                "authority.pdf", b"%PDF-1.7 authority", content_type="application/pdf"
            ),
        }
        submit_request = self.factory.post("/api/government/apply/", payload, format="multipart")
        force_authenticate(submit_request, user=self.applicant)

        with self.captureOnCommitCallbacks(execute=True):
            submitted = GovernmentApplicationSubmitView.as_view()(submit_request)

        self.assertEqual(submitted.status_code, 201)
        self.assertEqual(submitted.data["attempt_number"], 1)
        notify.assert_called_once()
        self.assertEqual(
            GovernmentVerificationRequest.objects.filter(user=self.applicant).count(),
            1,
        )

        storage.storage.from_.return_value.create_signed_url.return_value = {
            "signedURL": "https://storage.example/authority"
        }
        queue_request = self.factory.get(
            "/api/government/admin/verification-requests/",
            {"status": "pending"},
        )
        force_authenticate(queue_request, user=self.admin)

        queue = AdminVerificationQueueView.as_view()(queue_request)

        self.assertEqual(queue.status_code, 200)
        self.assertEqual(len(queue.data), 1)
        self.assertEqual(queue.data[0]["id"], submitted.data["id"])
        self.assertEqual(queue.data[0]["email"], "district-officer@example.gov.in")
        self.assertEqual(queue.data[0]["status"], "pending")
        self.assertEqual(queue.data[0]["document_url"], "https://storage.example/authority")
