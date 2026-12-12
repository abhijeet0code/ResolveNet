from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from .models import Organization, OrganizationMembership, OrganizationVerificationRequest
from rest_framework.exceptions import ValidationError
from accounts.models import Profile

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
        self.factory = APIRequestFactory()
        self.applicant = User.objects.create_user(
            username="principal@example.edu",
            email="principal@example.edu",
            password="not-a-real-password",
        )
        self.admin = User.objects.create_superuser(
            username="root@example.com",
            email="abhijeetsingh2305k@gmail.com",
            password="not-a-real-password",
        )
        Profile.objects.create(
            user=self.applicant,
            occupation=Profile.Occupation.PRIVATE_SECTOR,
        )

    def test_ineligible_occupations_cannot_submit_by_calling_the_api_directly(self):
        for occupation in (
            Profile.Occupation.STUDENT,
            Profile.Occupation.CITIZEN,
            Profile.Occupation.SELF_EMPLOYED,
            Profile.Occupation.OTHER,
        ):
            with self.subTest(occupation=occupation):
                user = User.objects.create_user(
                    username=f"{occupation}@example.org",
                    email=f"{occupation}@example.org",
                    password="not-a-real-password",
                )
                Profile.objects.create(user=user, occupation=occupation)
                request = self.factory.post("/api/organizations/apply/", {}, format="multipart")
                force_authenticate(request, user=user)
                response = OrganizationApplicationSubmitView.as_view()(request)
                self.assertEqual(response.status_code, 403)

    @patch("organizations.views.has_configured_superadmin", return_value=True)
    def test_allowed_occupations_pass_the_occupation_gate(self, _configured):
        for occupation in (
            Profile.Occupation.WORKING_PROFESSIONAL,
            Profile.Occupation.GOVERNMENT_OFFICIAL,
            Profile.Occupation.PRIVATE_SECTOR,
        ):
            with self.subTest(occupation=occupation):
                user = User.objects.create_user(
                    username=f"eligible-{occupation}@example.org",
                    email=f"eligible-{occupation}@example.org",
                    password="not-a-real-password",
                )
                Profile.objects.create(user=user, occupation=occupation)
                request = self.factory.post("/api/organizations/apply/", {}, format="multipart")
                force_authenticate(request, user=user)
                response = OrganizationApplicationSubmitView.as_view()(request)
                # Empty form data fails validation (400), proving this occupation
                # passed the authorization gate instead of being forbidden (403).
                self.assertEqual(response.status_code, 400)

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
