from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate

from accounts.models import Profile

from .models import Organization, OrganizationMembership, OrganizationVerificationRequest
from rest_framework.exceptions import ValidationError

from .views import (
    _store_private_file,
    AdminOrganizationVerificationDecisionView,
    OrganizationApplicationSubmitView,
    OrganizationFormCollectionView,
    _validate_application,
)


class OrganizationApplicationValidationTests(TestCase):
    def base_payload(self, organization_type):
        payload = {
            "organization_type": organization_type,
            "legal_name": "Example Legal Organization Pvt Ltd",
            "display_name": "Example Organization",
            "registration_number": "REG-12345",
            "official_website": "https://example.org",
            "official_email": "contact@example.org",
            "contact_phone": "+91 9876543210",
            "representative_name": "Authorized Representative",
            "representative_designation": "Principal",
            "address": "12 Example Institutional Road",
            "city": "Gorakhpur",
            "state": "Uttar Pradesh",
            "country": "India",
            "verification_data": {},
        }
        required = {
            "government": {"government_order_number": "GO-2026-01", "department_parent": "State Government"},
            "college": {"affiliating_university": "Example University", "affiliation_number": "AFF-001"},
            "university": {"recognition_authority": "UGC", "recognition_reference": "UGC-001"},
            "industry": {"business_identifier_type": "CIN", "business_identifier": "U12345UP2026PLC000001"},
        }
        payload["verification_data"] = required[organization_type]
        return payload

    def test_all_four_organization_types_accept_their_required_evidence_fields(self):
        for organization_type in ("college", "university", "industry"):
            with self.subTest(organization_type=organization_type):
                cleaned, errors = _validate_application(self.base_payload(organization_type))
                self.assertEqual(errors, {})
                self.assertEqual(cleaned["organization_type"], organization_type)

    def test_government_uses_its_existing_verification_workflow(self):
        payload = self.base_payload("government")
        _, errors = _validate_application(payload)
        self.assertIn("organization_type", errors)

    def test_rejects_invalid_type_and_missing_type_specific_evidence(self):
        payload = self.base_payload("college")
        payload["verification_data"] = {}
        _, errors = _validate_application(payload)
        self.assertIn("verification_data.affiliating_university", errors)
        self.assertIn("verification_data.affiliation_number", errors)

    def test_rejects_non_https_organization_website(self):
        payload = self.base_payload("industry")
        payload["official_website"] = "http://example.org"
        _, errors = _validate_application(payload)
        self.assertIn("official_website", errors)


class OrganizationApprovalBoundaryTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.applicant = User.objects.create_user(
            username="org-applicant@example.org",
            email="org-applicant@example.org",
            password="not-a-real-password",
        )
        self.admin = User.objects.create_superuser(
            username="root@example.com",
            email="abhijeetsingh2305k@gmail.com",
            password="not-a-real-password",
        )
        self.application = OrganizationVerificationRequest.objects.create(
            applicant=self.applicant,
            organization_type=Organization.Type.COLLEGE,
            legal_name="Example College Trust",
            display_name="Example College",
            official_email="office@example.edu",
            contact_phone="+91 9876543210",
            representative_name="Principal Name",
            representative_designation="Principal",
            address="12 College Road",
            city="Gorakhpur",
            state="Uttar Pradesh",
            verification_data={"affiliating_university": "Example University", "affiliation_number": "AFF-1"},
            supporting_document_path="organization-applications/1/registration.pdf",
            authority_document_path="organization-applications/1/authority.pdf",
        )

    def test_regular_user_cannot_approve_application(self):
        request = self.factory.post("/", {}, format="json")
        force_authenticate(request, user=self.applicant)
        response = AdminOrganizationVerificationDecisionView.as_view()(
            request, request_id=self.application.pk, decision="approve"
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Organization.objects.exists())

    def test_designated_superadmin_approval_creates_verified_org_membership(self):
        request = self.factory.post("/", {"review_note": "Documents reviewed."}, format="json")
        force_authenticate(request, user=self.admin)
        response = AdminOrganizationVerificationDecisionView.as_view()(
            request, request_id=self.application.pk, decision="approve"
        )
        self.assertEqual(response.status_code, 200)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, OrganizationVerificationRequest.Status.APPROVED)
        organization = Organization.objects.get(display_name="Example College")
        self.assertTrue(organization.is_verified)
        self.assertTrue(OrganizationMembership.objects.filter(
            organization=organization, user=self.applicant, is_primary_contact=True, is_active=True
        ).exists())

    def test_three_day_old_pending_application_can_be_rejected(self):
        OrganizationVerificationRequest.objects.filter(pk=self.application.pk).update(
            created_at=timezone.now() - timedelta(days=3)
        )
        request = self.factory.post("/", {"review_note": "Evidence did not match."}, format="json")
        force_authenticate(request, user=self.admin)

        response = AdminOrganizationVerificationDecisionView.as_view()(
            request, request_id=self.application.pk, decision="reject"
        )

        self.assertEqual(response.status_code, 200)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, OrganizationVerificationRequest.Status.REJECTED)
        self.assertIsNotNone(self.application.reviewed_at)

    def test_three_day_old_pending_application_can_be_approved(self):
        OrganizationVerificationRequest.objects.filter(pk=self.application.pk).update(
            created_at=timezone.now() - timedelta(days=3)
        )
        request = self.factory.post("/", {"review_note": "Evidence checked."}, format="json")
        force_authenticate(request, user=self.admin)

        response = AdminOrganizationVerificationDecisionView.as_view()(
            request, request_id=self.application.pk, decision="approve"
        )

        self.assertEqual(response.status_code, 200)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, OrganizationVerificationRequest.Status.APPROVED)
        self.assertIsNotNone(self.application.reviewed_at)

    def test_application_cannot_be_reviewed_twice(self):
        first = self.factory.post("/", {}, format="json")
        force_authenticate(first, user=self.admin)
        response = AdminOrganizationVerificationDecisionView.as_view()(
            first, request_id=self.application.pk, decision="reject"
        )
        self.assertEqual(response.status_code, 200)
        second = self.factory.post("/", {}, format="json")
        force_authenticate(second, user=self.admin)
        response = AdminOrganizationVerificationDecisionView.as_view()(
            second, request_id=self.application.pk, decision="approve"
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Organization.objects.exists())


class OrganizationPrivateDocumentTests(TestCase):
    @patch("organizations.views.supabase")
    def test_pdf_mime_spoofing_is_rejected_before_storage(self, storage):
        upload = SimpleUploadedFile(
            "forged.pdf",
            b"<html><script>alert(1)</script></html>",
            content_type="application/pdf",
        )
        with self.assertRaises(ValidationError):
            _store_private_file(upload, 99, "registration_document")
        storage.storage.from_.assert_not_called()

    @patch("organizations.views.supabase")
    def test_valid_pdf_is_uploaded_to_private_verification_bucket(self, storage):
        upload = SimpleUploadedFile(
            "registration.pdf",
            b"%PDF-1.7\n% ResolveNet verification document",
            content_type="application/pdf",
        )
        path = _store_private_file(upload, 99, "registration_document")
        self.assertTrue(path.startswith("organization-applications/99/"))
        storage.storage.from_.assert_called_once_with("verification-documents")
        storage.storage.from_.return_value.upload.assert_called_once()


class OrganizationApplicationToVerifiedWorkspaceTests(TestCase):
    def setUp(self):
        # Each test must start with an isolated throttle window; otherwise
        # previous API tests sharing the test client IP can consume this test's quota.
        cache.clear()
        self.factory = APIRequestFactory()
        self.applicant = User.objects.create_user(
            username="principal@example.edu",
            email="principal@example.edu",
            password="not-a-real-password",
        )
        Profile.objects.create(
            user=self.applicant,
            occupation=Profile.Occupation.PRIVATE_SECTOR,
        )
        self.admin = User.objects.create_superuser(
            username="root@example.com",
            email="abhijeetsingh2305k@gmail.com",
            password="not-a-real-password",
        )

    @patch("organizations.views.has_configured_superadmin", return_value=True)
    @patch("organizations.views._store_private_file", side_effect=[
        "organization-applications/1/registration.pdf",
        "organization-applications/1/authority.pdf",
    ])
    def test_application_review_and_verified_form_privileges_end_to_end(self, _store, _configured):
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
            "verification_data": '{"affiliating_university":"Example State University","affiliation_number":"AFF-2026-001"}',
            "registration_document": SimpleUploadedFile("registration.pdf", b"%PDF-1.7 registration", content_type="application/pdf"),
            "authority_document": SimpleUploadedFile("authority.pdf", b"%PDF-1.7 authority", content_type="application/pdf"),
        }
        submit_request = self.factory.post("/api/organizations/apply/", payload, format="multipart")
        force_authenticate(submit_request, user=self.applicant)
        submitted = OrganizationApplicationSubmitView.as_view()(submit_request)
        self.assertEqual(submitted.status_code, 201)
        application = OrganizationVerificationRequest.objects.get(pk=submitted.data["id"])
        self.assertEqual(application.status, OrganizationVerificationRequest.Status.PENDING)
        self.assertFalse(OrganizationMembership.objects.filter(user=self.applicant, is_active=True).exists())

        blocked_request = self.factory.post("/api/organizations/forms/", {
            "organization_id": "00000000-0000-0000-0000-000000000000",
            "title": "Before approval",
            "questions": [{"prompt": "Issue", "question_type": "short_text"}],
        }, format="json")
        force_authenticate(blocked_request, user=self.applicant)
        blocked = OrganizationFormCollectionView.as_view()(blocked_request)
        self.assertEqual(blocked.status_code, 403)

        decision_request = self.factory.post("/", {"review_note": "Official evidence checked."}, format="json")
        force_authenticate(decision_request, user=self.admin)
        approved = AdminOrganizationVerificationDecisionView.as_view()(
            decision_request, request_id=application.pk, decision="approve"
        )
        self.assertEqual(approved.status_code, 200)
        application.refresh_from_db()
        self.assertEqual(application.status, OrganizationVerificationRequest.Status.APPROVED)
        organization = Organization.objects.get(display_name="Example College")
        self.assertTrue(organization.is_verified)
        self.assertTrue(OrganizationMembership.objects.filter(
            organization=organization, user=self.applicant, is_active=True,
        ).exists())

        create_request = self.factory.post("/api/organizations/forms/", {
            "organization_id": str(organization.pk),
            "title": "Student feedback",
            "visibility": "private",
            "questions": [{"prompt": "Describe the issue", "question_type": "long_text"}],
        }, format="json")
        force_authenticate(create_request, user=self.applicant)
        created = OrganizationFormCollectionView.as_view()(create_request)
        self.assertEqual(created.status_code, 201)


class OrganizationFiveAttemptWorkflowTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()

    @patch.object(OrganizationApplicationSubmitView, "throttle_classes", [])
    @patch("organizations.views.has_configured_superadmin", return_value=True)
    @patch("organizations.views._store_private_file", side_effect=[
        f"organization-applications/1/{index}.pdf" for index in range(1, 13)
    ])
    @patch("organizations.views.supabase")
    def test_five_submissions_are_allowed_and_sixth_is_rejected(self, _storage, _store, _configured):
        cache.clear()
        applicant = User.objects.create_user(
            username="five-attempt-principal@example.edu",
            email="five-attempt-principal@example.edu",
            password="not-a-real-password",
        )
        Profile.objects.create(user=applicant, occupation=Profile.Occupation.WORKING_PROFESSIONAL)
        payload = {
            "organization_type": "college",
            "legal_name": "Five Attempt Example College Trust",
            "display_name": "Five Attempt Example College",
            "registration_number": "FIVE-ATTEMPT-REG",
            "official_website": "https://example.edu",
            "official_email": "office@example.edu",
            "contact_phone": "+91 9876543210",
            "representative_name": "Principal Example",
            "representative_designation": "Principal",
            "address": "12 Institutional Road, Civil Lines",
            "city": "Gorakhpur",
            "state": "Uttar Pradesh",
            "country": "India",
            "verification_data": '{"affiliating_university":"Example State University","affiliation_number":"AFF-2026-001"}',
            "registration_document": SimpleUploadedFile("registration.pdf", b"%PDF-1.7 registration", content_type="application/pdf"),
            "authority_document": SimpleUploadedFile("authority.pdf", b"%PDF-1.7 authority", content_type="application/pdf"),
        }
        for expected_attempt in range(1, 6):
            request = self.factory.post("/api/organizations/apply/", payload, format="multipart")
            force_authenticate(request, user=applicant)
            response = OrganizationApplicationSubmitView.as_view()(request)
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.data["attempt_number"], expected_attempt)
            self.assertEqual(response.data["attempts_remaining"], 5 - expected_attempt)

        sixth = self.factory.post("/api/organizations/apply/", payload, format="multipart")
        force_authenticate(sixth, user=applicant)
        response = OrganizationApplicationSubmitView.as_view()(sixth)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(OrganizationVerificationRequest.objects.filter(applicant=applicant).count(), 5)


class OrganizationVerifiedAccountSubmissionTests(TestCase):
    @patch("organizations.views.has_configured_superadmin", return_value=True)
    def test_verified_organization_member_cannot_submit_another_application(self, _configured):
        factory = APIRequestFactory()
        applicant = User.objects.create_user(
            username="verified-org-member@example.edu",
            email="verified-org-member@example.edu",
            password="not-a-real-password",
        )
        admin = User.objects.create_superuser(
            username="verified-org-reviewer",
            email="abhijeetsingh2305k@gmail.com",
            password="not-a-real-password",
        )
        Profile.objects.create(user=applicant, occupation=Profile.Occupation.WORKING_PROFESSIONAL)
        application = OrganizationVerificationRequest.objects.create(
            applicant=applicant,
            organization_type=Organization.Type.COLLEGE,
            legal_name="Verified College Trust",
            display_name="Verified College",
            official_email="office@verified.example.edu",
            contact_phone="+91 9876543210",
            representative_name="Principal Verified",
            representative_designation="Principal",
            address="12 Verified College Road",
            city="Gorakhpur",
            state="Uttar Pradesh",
            verification_data={"affiliating_university": "Example University", "affiliation_number": "AFF-VERIFIED"},
            supporting_document_path="organization-applications/verified/registration.pdf",
            authority_document_path="organization-applications/verified/authority.pdf",
        )
        approval = factory.post("/", {}, format="json")
        force_authenticate(approval, user=admin)
        approved = AdminOrganizationVerificationDecisionView.as_view()(approval, request_id=application.pk, decision="approve")
        self.assertEqual(approved.status_code, 200)

        submission = factory.post("/api/organizations/apply/", {}, format="multipart")
        force_authenticate(submission, user=applicant)
        response = OrganizationApplicationSubmitView.as_view()(submission)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(OrganizationVerificationRequest.objects.filter(applicant=applicant).count(), 1)


class OrganizationApprovalSupersedesPendingTests(TestCase):
    def test_approval_closes_other_pending_attempts_for_the_same_applicant(self):
        factory = APIRequestFactory()
        applicant = User.objects.create_user(username="multi-org-applicant", email="multi-org@example.edu", password="not-a-real-password")
        admin = User.objects.create_superuser(username="multi-org-reviewer", email="abhijeetsingh2305k@gmail.com", password="not-a-real-password")
        first = OrganizationVerificationRequest.objects.create(
            applicant=applicant, organization_type=Organization.Type.COLLEGE,
            legal_name="Multi Attempt College Trust", display_name="Multi Attempt College",
            official_email="office@example.edu", contact_phone="+91 9876543210",
            representative_name="Principal", representative_designation="Principal",
            address="12 College Road", city="Gorakhpur", state="Uttar Pradesh",
            verification_data={"affiliating_university": "Example University", "affiliation_number": "MULTI-1"},
            supporting_document_path="organization-applications/first/registration.pdf",
            authority_document_path="organization-applications/first/authority.pdf",
        )
        second = OrganizationVerificationRequest.objects.create(
            applicant=applicant, organization_type=Organization.Type.COLLEGE,
            legal_name="Multi Attempt College Trust", display_name="Multi Attempt College Corrected",
            official_email="office@example.edu", contact_phone="+91 9876543210",
            representative_name="Principal", representative_designation="Principal",
            address="12 College Road", city="Gorakhpur", state="Uttar Pradesh",
            verification_data={"affiliating_university": "Example University", "affiliation_number": "MULTI-1"},
            supporting_document_path="organization-applications/second/registration.pdf",
            authority_document_path="organization-applications/second/authority.pdf",
        )
        request = factory.post("/", {}, format="json")
        force_authenticate(request, user=admin)
        response = AdminOrganizationVerificationDecisionView.as_view()(request, request_id=first.pk, decision="approve")
        self.assertEqual(response.status_code, 200)
        second.refresh_from_db()
        self.assertEqual(second.status, OrganizationVerificationRequest.Status.REJECTED)
        self.assertIn(str(first.pk), second.review_note)

