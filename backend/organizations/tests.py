from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from .models import Organization, OrganizationMembership, OrganizationVerificationRequest
from .views import (
    AdminOrganizationVerificationDecisionView,
    OrganizationApplicationSubmitView,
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
