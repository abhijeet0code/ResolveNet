from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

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
