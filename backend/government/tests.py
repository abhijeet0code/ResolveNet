from django.contrib.auth.models import User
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
