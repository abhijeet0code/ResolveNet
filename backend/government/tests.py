from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from accounts.models import Profile
from organizations.models import Organization, OrganizationMembership
from .models import Department, DepartmentMembership, GovernmentVerificationRequest
from .application_views import AdminVerificationDecisionView


class GovernmentPrivilegeBoundaryTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.department = Department.objects.create(name="Test Department", slug="test-department", city="Gorakhpur", state="Uttar Pradesh")
        self.applicant = User.objects.create_user(username="applicant@example.com", email="applicant@example.com", password="not-a-real-password")
        self.admin = User.objects.create_superuser(username="root@example.com", email="abhijeetsingh2305k@gmail.com", password="not-a-real-password")
        self.request = GovernmentVerificationRequest.objects.create(
            user=self.applicant, department=self.department,
            official_email="officer@example.gov.in", designation="Officer",
            supporting_document_path="applications/test/authorisation.pdf",
        )

    def test_normal_user_cannot_approve_government_request(self):
        normal_user = User.objects.create_user(username="normal@example.com", email="normal@example.com", password="not-a-real-password")
        request = self.factory.post("/", {"review_note": "approved"}, format="json")
        force_authenticate(request, user=normal_user)
        response = AdminVerificationDecisionView.as_view()(request, request_id=self.request.pk, decision="approve")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.request.status, GovernmentVerificationRequest.Status.PENDING)
        self.assertFalse(DepartmentMembership.objects.filter(user=self.applicant).exists())

    def test_approval_requires_superuser_and_creates_membership(self):
        request = self.factory.post("/", {"review_note": "verified"}, format="json")
        force_authenticate(request, user=self.admin)
        response = AdminVerificationDecisionView.as_view()(request, request_id=self.request.pk, decision="approve")
        self.assertEqual(response.status_code, 200)
        self.applicant.refresh_from_db()
        self.assertEqual(self.applicant.profile.role, Profile.Role.OFFICIAL)
        self.assertTrue(DepartmentMembership.objects.filter(user=self.applicant, department=self.department, is_active=True).exists())
        self.department.refresh_from_db()
        self.assertIsNotNone(self.department.organization_id)
        self.assertTrue(self.department.organization.is_verified)
        self.assertTrue(OrganizationMembership.objects.filter(
            organization=self.department.organization, user=self.applicant, is_active=True
        ).exists())

    def test_request_cannot_be_approved_twice(self):
        request = self.factory.post("/", {}, format="json")
        force_authenticate(request, user=self.admin)
        first = AdminVerificationDecisionView.as_view()(request, request_id=self.request.pk, decision="approve")
        self.assertEqual(first.status_code, 200)
        second_request = self.factory.post("/", {}, format="json")
        force_authenticate(second_request, user=self.admin)
        second = AdminVerificationDecisionView.as_view()(second_request, request_id=self.request.pk, decision="approve")
        self.assertEqual(second.status_code, 400)


from .application_views import GovernmentApplicationSubmitView


class GovernmentApplicationOccupationGateTests(TestCase):
    def test_student_cannot_submit_government_verification_application(self):
        student = User.objects.create_user(
            username="student@example.com",
            email="student@example.com",
            password="not-a-real-password",
        )
        Profile.objects.create(user=student, occupation=Profile.Occupation.STUDENT)
        request = APIRequestFactory().post("/api/government/apply/", {}, format="multipart")
        force_authenticate(request, user=student)

        response = GovernmentApplicationSubmitView.as_view()(request)

        self.assertEqual(response.status_code, 403)
        self.assertIn("Government Official occupation", str(response.data))

    def test_government_occupation_is_required_even_when_profile_exists(self):
        citizen = User.objects.create_user(
            username="citizen@example.com",
            email="citizen@example.com",
            password="not-a-real-password",
        )
        Profile.objects.create(user=citizen, occupation=Profile.Occupation.CITIZEN)
        request = APIRequestFactory().post("/api/government/apply/", {}, format="multipart")
        force_authenticate(request, user=citizen)

        response = GovernmentApplicationSubmitView.as_view()(request)

        self.assertEqual(response.status_code, 403)


class GovernmentFiveAttemptWorkflowTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()

    @patch.object(GovernmentApplicationSubmitView, "throttle_classes", [])
    @patch("government.application_views.supabase")
    @patch("government.application_views.has_configured_superadmin", return_value=True)
    @patch("government.application_views._upload_authorisation_document", side_effect=[
        f"applications/1/{index}.pdf" for index in range(1, 7)
    ])
    def test_five_submissions_are_allowed_and_sixth_is_rejected(self, _upload, _configured, _storage, _throttles):
        from django.core.files.uploadedfile import SimpleUploadedFile

        cache.clear()
        applicant = User.objects.create_user(
            username="official-five@example.gov.in",
            email="official-five@example.gov.in",
            password="not-a-real-password",
        )
        Profile.objects.create(user=applicant, occupation=Profile.Occupation.GOVERNMENT_OFFICIAL)
        payload = {
            "department_name": "District Disaster Management Authority",
            "applicant_name": "Test Official",
            "office_address": "District Collectorate Main Office",
            "district": "Gorakhpur",
            "state": "Uttar Pradesh",
            "official_email": "official@example.gov.in",
            "phone": "+91 9876543210",
            "designation": "District Officer",
            "jurisdiction": "District",
            "reason": "I am responsible for coordinating district disaster response and public complaint resolution.",
            "supporting_document": SimpleUploadedFile("authority.pdf", b"%PDF-1.7 test", content_type="application/pdf"),
        }
        for expected_attempt in range(1, 6):
            request = self.factory.post("/api/government/apply/", payload, format="multipart")
            force_authenticate(request, user=applicant)
            response = GovernmentApplicationSubmitView.as_view()(request)
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.data["attempt_number"], expected_attempt)
            self.assertEqual(response.data["attempts_remaining"], 5 - expected_attempt)

        sixth = self.factory.post("/api/government/apply/", payload, format="multipart")
        force_authenticate(sixth, user=applicant)
        response = GovernmentApplicationSubmitView.as_view()(sixth)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(GovernmentVerificationRequest.objects.filter(user=applicant).count(), 5)


class GovernmentVerifiedAccountSubmissionTests(TestCase):
    @patch("government.application_views.has_configured_superadmin", return_value=True)
    def test_verified_official_cannot_submit_another_application(self, _configured):
        factory = APIRequestFactory()
        applicant = User.objects.create_user(
            username="verified-official@example.gov.in",
            email="verified-official@example.gov.in",
            password="not-a-real-password",
        )
        admin = User.objects.create_superuser(
            username="verified-reviewer",
            email="abhijeetsingh2305k@gmail.com",
            password="not-a-real-password",
        )
        Profile.objects.create(user=applicant, occupation=Profile.Occupation.GOVERNMENT_OFFICIAL)
        department = Department.objects.create(name="Verified Department", slug="verified-department")
        application = GovernmentVerificationRequest.objects.create(
            user=applicant,
            department=department,
            department_name=department.name,
            official_email="verified@example.gov.in",
            phone="+91 9876543210",
            designation="Officer",
            supporting_document_path="applications/verified/authority.pdf",
        )
        approval = factory.post("/", {}, format="json")
        force_authenticate(approval, user=admin)
        approved = AdminVerificationDecisionView.as_view()(approval, request_id=application.pk, decision="approve")
        self.assertEqual(approved.status_code, 200)

        submission = factory.post("/api/government/apply/", {}, format="multipart")
        force_authenticate(submission, user=applicant)
        response = GovernmentApplicationSubmitView.as_view()(submission)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(GovernmentVerificationRequest.objects.filter(user=applicant).count(), 1)


class GovernmentApprovalSupersedesPendingTests(TestCase):
    def test_approval_closes_other_pending_attempts_for_the_same_applicant(self):
        factory = APIRequestFactory()
        applicant = User.objects.create_user(username="multi-attempt-official", email="multi-official@example.gov.in", password="not-a-real-password")
        admin = User.objects.create_superuser(username="multi-reviewer", email="abhijeetsingh2305k@gmail.com", password="not-a-real-password")
        Profile.objects.create(user=applicant, occupation=Profile.Occupation.GOVERNMENT_OFFICIAL)
        department = Department.objects.create(name="Roads Department", slug="roads-department")
        first = GovernmentVerificationRequest.objects.create(
            user=applicant, department_name="Roads Department", department=department,
            official_email="roads@example.gov.in", phone="+91 9876543210", designation="Officer",
            supporting_document_path="applications/roads/first.pdf",
        )
        second = GovernmentVerificationRequest.objects.create(
            user=applicant, department_name="Roads Department Updated",
            official_email="roads2@example.gov.in", phone="+91 9876543211", designation="Officer",
            supporting_document_path="applications/roads/second.pdf",
        )
        request = factory.post("/", {}, format="json")
        force_authenticate(request, user=admin)
        response = AdminVerificationDecisionView.as_view()(request, request_id=first.pk, decision="approve")
        self.assertEqual(response.status_code, 200)
        second.refresh_from_db()
        self.assertEqual(second.status, GovernmentVerificationRequest.Status.REJECTED)
        self.assertIn(str(first.pk), second.review_note)

