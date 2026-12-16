from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient, APIRequestFactory, force_authenticate

from accounts.models import Profile

from organizations.models import Organization, OrganizationVerificationRequest
from organizations.views import AdminOrganizationVerificationQueueView


class OrganizationVerificationAdminQueueTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.admin = User.objects.create_superuser(
            username="designated-admin",
            email="abhijeetsingh2305k@gmail.com",
            password="not-a-real-password",
        )
        self.third_admin = User.objects.create_superuser(
            username="resolvenet26@gmail.com",
            email="resolvenet26@gmail.com",
            password="not-a-real-password",
        )
        self.applicant = User.objects.create_user(
            username="university-contact@sample.edu",
            email="university-contact@sample.edu",
            password="not-a-real-password",
        )
        self.application = OrganizationVerificationRequest.objects.create(
            applicant=self.applicant,
            organization_type=Organization.Type.UNIVERSITY,
            legal_name="Sample University Trust",
            display_name="Sample University",
            registration_number="UNI-2026-001",
            official_website="https://sample.edu",
            official_email="registrar@sample.edu",
            contact_phone="+91 9876543210",
            representative_name="University Registrar",
            representative_designation="Registrar",
            address="12 University Road, Civil Lines",
            city="Gorakhpur",
            state="Uttar Pradesh",
            verification_data={
                "recognition_authority": "UGC",
                "recognition_reference": "UGC-2026-001",
            },
            supporting_document_path="organization-applications/university/registration.pdf",
            authority_document_path="organization-applications/university/authority.pdf",
        )

    @patch("organizations.views.supabase")
    def test_designated_admin_receives_pending_application_from_another_email(self, storage):
        storage.storage.from_.return_value.create_signed_url.side_effect = [
            {"signedURL": "https://storage.example/registration"},
            {"signedURL": "https://storage.example/authority"},
        ]
        request = self.factory.get("/api/organizations/admin/verification-requests/", {"status": "pending"})
        force_authenticate(request, user=self.admin)

        response = AdminOrganizationVerificationQueueView.as_view()(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        item = response.data[0]
        self.assertEqual(item["id"], str(self.application.pk))
        self.assertEqual(item["applicant_email"], "university-contact@sample.edu")
        self.assertEqual(item["official_email"], "registrar@sample.edu")
        self.assertEqual(item["organization_type"], Organization.Type.UNIVERSITY)
        self.assertEqual(item["status"], OrganizationVerificationRequest.Status.PENDING)
        self.assertEqual(item["documents"]["registration_document"], "https://storage.example/registration")
        self.assertEqual(item["documents"]["authority_document"], "https://storage.example/authority")

    def test_non_admin_cannot_read_organization_verification_queue(self):
        request = self.factory.get("/api/organizations/admin/verification-requests/")
        force_authenticate(request, user=self.applicant)

        response = AdminOrganizationVerificationQueueView.as_view()(request)

        self.assertEqual(response.status_code, 403)


    @patch("organizations.views.supabase")
    def test_third_designated_admin_can_read_organization_verification_queue(self, storage):
        storage.storage.from_.return_value.create_signed_url.side_effect = [
            {"signedURL": "https://storage.example/registration"},
            {"signedURL": "https://storage.example/authority"},
        ]
        request = self.factory.get("/api/organizations/admin/verification-requests/", {"status": "pending"})
        force_authenticate(request, user=self.third_admin)

        response = AdminOrganizationVerificationQueueView.as_view()(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["applicant_email"], "university-contact@sample.edu")


class CitizenOrganizationSubmissionDeliveryTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.applicant = User.objects.create_user(
            username="citizen.applicant@example.com",
            email="citizen.applicant@example.com",
            password="not-a-real-password",
        )
        Profile.objects.create(
            user=self.applicant,
            occupation=Profile.Occupation.CITIZEN,
        )
        self.admin = User.objects.create_superuser(
            username="designated-admin",
            email="abhijeetsingh2305k@gmail.com",
            password="not-a-real-password",
        )

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        EMAIL_HOST_USER="resolvenet@example.com",
        EMAIL_HOST_PASSWORD="test-app-password",
        DEFAULT_FROM_EMAIL="resolvenet@example.com",
    )
    def test_citizen_submission_is_persisted_listed_for_admin_and_notifies_all_three(self):
        mail.outbox.clear()
        payload = {
            "organization_type": "university",
            "legal_name": "Citizen Submitted University Trust",
            "display_name": "Citizen Submitted University",
            "registration_number": "CIT-UNI-2026-001",
            "official_website": "https://citizen-university.example.edu",
            "official_email": "registrar@citizen-university.example.edu",
            "contact_phone": "+91 9876543210",
            "representative_name": "University Registrar",
            "representative_designation": "Registrar",
            "address": "12 University Road, Civil Lines",
            "city": "Gorakhpur",
            "state": "Uttar Pradesh",
            "country": "India",
            "verification_data": '{"recognition_authority":"UGC","recognition_reference":"UGC-CIT-001"}',
            "registration_document": SimpleUploadedFile(
                "registration.pdf", b"%PDF-1.7 registration", content_type="application/pdf"
            ),
            "authority_document": SimpleUploadedFile(
                "authority.pdf", b"%PDF-1.7 authority", content_type="application/pdf"
            ),
        }

        with patch(
            "organizations.views._store_private_file",
            side_effect=[
                "organization-applications/citizen/registration.pdf",
                "organization-applications/citizen/authority.pdf",
            ],
        ), patch("organizations.views.supabase") as storage:
            storage.storage.from_.return_value.create_signed_url.side_effect = [
                {"signedURL": "https://storage.example/registration"},
                {"signedURL": "https://storage.example/authority"},
            ]
            self.client.force_authenticate(user=self.applicant)
            with self.captureOnCommitCallbacks(execute=True):
                submitted = self.client.post(
                    "/api/organizations/apply/", payload, format="multipart"
                )

            self.assertEqual(submitted.status_code, 201)
            self.assertEqual(OrganizationVerificationRequest.objects.count(), 1)

            self.client.force_authenticate(user=self.admin)
            queue = self.client.get(
                "/api/organizations/admin/verification-requests/?status=pending"
            )

        self.assertEqual(queue.status_code, 200)
        self.assertEqual(len(queue.data), 1)
        self.assertEqual(queue.data[0]["id"], submitted.data["id"])
        self.assertEqual(queue.data[0]["applicant_email"], "citizen.applicant@example.com")
        self.assertEqual(queue.data[0]["organization_type"], Organization.Type.UNIVERSITY)
        self.assertEqual(queue.data[0]["status"], OrganizationVerificationRequest.Status.PENDING)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            set(mail.outbox[0].to),
            {
                "abhijeetsingh2305k@gmail.com",
                "abhijeetsingh0code@gmail.com",
                "resolvenet26@gmail.com",
            },
        )
