from unittest.mock import patch, MagicMock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core import mail
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.jwt_authentication import issue_access_token
from accounts.models import Profile
from organizations.models import OrganizationMembership
from rest_framework.exceptions import ValidationError
from .application_views import _upload_authorisation_document
from .models import Department, DepartmentMembership, GovernmentVerificationRequest

User = get_user_model()


class GovernmentVerificationWorkflowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.applicant = User.objects.create_user(
            username="official@example.gov.in",
            email="official@example.gov.in",
            password="Strong-Test-Password-2026!",
        )
        Profile.objects.create(
            user=self.applicant,
            occupation=Profile.Occupation.GOVERNMENT_OFFICIAL,
        )
        self.admin = User.objects.create_superuser(
            username="superadmin",
            email="abhijeetsingh2305k@gmail.com",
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

    @patch("government.application_views.supabase")
    def test_application_waits_for_super_admin_approval(self, storage):
        storage.storage.from_.return_value = MagicMock()
        self.authenticate(self.applicant)
        response = self.client.post(
            "/api/government/apply/",
            self.application_data(),
            format="multipart",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(GovernmentVerificationRequest.objects.count(), 1)
        saved_request = GovernmentVerificationRequest.objects.get()
        self.assertEqual(saved_request.applicant_name, "Test Government Applicant")
        self.assertEqual(saved_request.office_address, "Municipal Office, Golghar Road, Gorakhpur")
        self.assertEqual(saved_request.district, "Gorakhpur")
        self.assertEqual(saved_request.state, "Uttar Pradesh")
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
        department.refresh_from_db()
        self.assertIsNotNone(department.organization)
        self.assertTrue(department.organization.is_verified)
        self.assertTrue(OrganizationMembership.objects.filter(
            user=self.applicant, organization=department.organization, is_active=True
        ).exists())
        self.assertEqual(Profile.objects.get(user=self.applicant).role, Profile.Role.OFFICIAL)

    def test_public_profile_does_not_expose_private_contact_fields(self):
        profile = Profile.objects.get(user=self.applicant)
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

    def test_non_allowlisted_superuser_cannot_read_or_change_verification_requests(self):
        other_admin = User.objects.create_superuser(
            username="otheradmin",
            email="not-authorised@example.com",
            password="Strong-Test-Password-2026!",
        )
        self.authenticate(other_admin)
        response = self.client.get("/api/government/admin/verification-requests/")
        self.assertEqual(response.status_code, 403)

    @patch("government.application_views.supabase")
    def test_corrected_application_can_be_resubmitted_while_first_is_pending(self, storage):
        storage.storage.from_.return_value = MagicMock()
        self.authenticate(self.applicant)
        first = self.client.post(
            "/api/government/apply/",
            self.application_data(),
            format="multipart",
        )
        corrected_data = self.application_data()
        corrected_data["department_name"] = "Updated Municipal Engineering Department"
        second = self.client.post(
            "/api/government/apply/",
            corrected_data,
            format="multipart",
        )
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(second.data["attempt_number"], 2)
        self.assertEqual(GovernmentVerificationRequest.objects.count(), 2)

    def test_unapproved_department_is_not_visible_for_tagging(self):
        active_department = Department.objects.create(
            name="Verified Department",
            slug="verified-department",
        )
        inactive_department = Department.objects.create(
            name="Unverified Department",
            slug="unverified-department",
        )
        DepartmentMembership.objects.create(
            user=self.applicant,
            department=active_department,
            designation="Engineer",
            is_active=True,
        )
        self.authenticate(self.applicant)
        response = self.client.get("/api/government/departments/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data], [active_department.id])
        self.assertNotIn(inactive_department.id, [item["id"] for item in response.data])

    def test_designated_admin_cannot_approve_without_authorisation_document(self):
        application = GovernmentVerificationRequest.objects.create(
            user=self.applicant,
            department_name="Municipal Engineering Department",
            applicant_name="Test Government Applicant",
            official_email="official@example.gov.in",
            phone="+91 9876543210",
            designation="Assistant Engineer",
        )
        self.authenticate(self.admin)
        response = self.client.post(
            f"/api/government/admin/verification-requests/{application.pk}/approve/",
            {"review_note": "Document missing."},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        application.refresh_from_db()
        self.assertEqual(application.status, GovernmentVerificationRequest.Status.PENDING)
        self.assertFalse(DepartmentMembership.objects.filter(user=self.applicant).exists())

    def test_non_allowlisted_superuser_cannot_approve_application(self):
        other_admin = User.objects.create_superuser(
            username="other-approver",
            email="not-authorised-approver@example.com",
            password="Strong-Test-Password-2026!",
        )
        application = GovernmentVerificationRequest.objects.create(
            user=self.applicant,
            department_name="Municipal Engineering Department",
            official_email="official@example.gov.in",
            phone="+91 9876543210",
            designation="Assistant Engineer",
        )
        self.authenticate(other_admin)
        response = self.client.post(
            f"/api/government/admin/verification-requests/{application.pk}/approve/",
            {"review_note": "Not authorised."},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        application.refresh_from_db()
        self.assertEqual(application.status, GovernmentVerificationRequest.Status.PENDING)
        self.assertFalse(DepartmentMembership.objects.filter(user=self.applicant).exists())

    def test_unauthenticated_user_can_read_public_profile_without_sensitive_fields(self):
        response = self.client.get(f"/api/auth/profiles/{self.applicant.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], self.applicant.pk)
        self.assertNotIn("email", response.data)
        self.assertNotIn("phone", response.data)

    def test_anonymous_user_cannot_submit_application(self):
        response = self.client.post(
            "/api/government/apply/",
            self.application_data(),
            format="multipart",
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(GovernmentVerificationRequest.objects.count(), 0)

    def test_document_mime_spoofing_is_rejected_by_file_signature(self):
        fake_pdf = SimpleUploadedFile(
            "fake.pdf",
            b"This is not a PDF file",
            content_type="application/pdf",
        )
        with self.assertRaises(ValidationError):
            _upload_authorisation_document(fake_pdf, self.applicant.pk)

    def test_incomplete_application_is_rejected_before_document_upload(self):
        self.authenticate(self.applicant)
        response = self.client.post(
            "/api/government/apply/",
            {"department_name": "Municipal Engineering Department"},
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(GovernmentVerificationRequest.objects.count(), 0)

    def test_second_designated_superadmin_can_read_verification_queue(self):
        second_admin = User.objects.create_superuser(
            username="second-designated-admin",
            email="abhijeetsingh0code@gmail.com",
            password="Strong-Test-Password-2026!",
        )
        self.authenticate(second_admin)
        response = self.client.get("/api/government/admin/verification-requests/")
        self.assertEqual(response.status_code, 200)

    def test_both_designated_superadmins_can_review_the_same_pending_request(self):
        application = GovernmentVerificationRequest.objects.create(
            user=self.applicant,
            department_name="Municipal Engineering Department",
            official_email="official@example.gov.in",
            phone="+91 9876543210",
            designation="Assistant Engineer",
            supporting_document_path="applications/1/test.pdf",
        )
        second_admin = User.objects.create_superuser(
            username="second-designated-admin",
            email="abhijeetsingh0code@gmail.com",
            password="Strong-Test-Password-2026!",
        )

        for reviewer in (self.admin, second_admin):
            self.authenticate(reviewer)
            response = self.client.get("/api/government/admin/verification-requests/")
            self.assertEqual(response.status_code, 200)

        self.authenticate(second_admin)
        response = self.client.post(
            f"/api/government/admin/verification-requests/{application.pk}/approve/",
            {"review_note": "Second designated administrator reviewed the document."},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        application.refresh_from_db()
        self.assertEqual(application.status, GovernmentVerificationRequest.Status.APPROVED)
        self.assertEqual(application.reviewed_by_id, second_admin.pk)

    @patch("government.application_views.supabase")
    def test_applications_remain_available_when_both_designated_admins_exist(self, storage):
        User.objects.create_superuser(
            username="second-designated-admin",
            email="abhijeetsingh0code@gmail.com",
            password="Strong-Test-Password-2026!",
        )
        storage.storage.from_.return_value = MagicMock()
        self.authenticate(self.applicant)
        response = self.client.post(
            "/api/government/apply/",
            self.application_data(),
            format="multipart",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(GovernmentVerificationRequest.objects.count(), 1)

    def test_superuser_without_staff_flag_cannot_review(self):
        nonstaff = User.objects.create_user(
            username="nonstaff-superuser",
            email="abhijeetsingh0code@gmail.com",
            password="Strong-Test-Password-2026!",
        )
        User.objects.filter(pk=nonstaff.pk).update(is_superuser=True, is_staff=False)
        nonstaff.refresh_from_db()
        self.authenticate(nonstaff)
        response = self.client.get("/api/government/admin/verification-requests/")
        self.assertEqual(response.status_code, 403)



    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        EMAIL_HOST_USER="resolvenet@example.com",
        EMAIL_HOST_PASSWORD="test-app-password",
        DEFAULT_FROM_EMAIL="resolvenet@example.com",
    )
    @patch("government.application_views.supabase")
    def test_government_submission_is_listed_in_admin_queue_and_notifies_all_three(self, storage):
        mail.outbox.clear()
        storage.storage.from_.return_value.create_signed_url.return_value = {
            "signedURL": "https://storage.example/government-authorisation"
        }
        storage.storage.from_.return_value.upload.return_value = {"path": "stored"}

        self.authenticate(self.applicant)
        with self.captureOnCommitCallbacks(execute=True):
            submitted = self.client.post(
                "/api/government/apply/",
                self.application_data(),
                format="multipart",
            )

        self.assertEqual(submitted.status_code, 201)
        self.assertEqual(GovernmentVerificationRequest.objects.count(), 1)

        self.authenticate(self.admin)
        queue = self.client.get("/api/government/admin/verification-requests/?status=pending")

        self.assertEqual(queue.status_code, 200)
        self.assertEqual(len(queue.data), 1)
        self.assertEqual(queue.data[0]["id"], submitted.data["id"])
        self.assertEqual(queue.data[0]["email"], self.applicant.email)
        self.assertEqual(queue.data[0]["status"], GovernmentVerificationRequest.Status.PENDING)
        self.assertEqual(queue.data[0]["document_url"], "https://storage.example/government-authorisation")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            set(mail.outbox[0].to),
            {
                "abhijeetsingh2305k@gmail.com",
                "abhijeetsingh0code@gmail.com",
                "resolvenet26@gmail.com",
            },
        )

    def test_applicant_can_read_only_their_own_verification_status(self):
        self.authenticate(self.applicant)
        empty = self.client.get("/api/government/my-application/")
        self.assertEqual(empty.status_code, 200)
        self.assertEqual(empty.data["status"], "not_submitted")

        application = GovernmentVerificationRequest.objects.create(
            user=self.applicant,
            department_name="Municipal Engineering Department",
            official_email="official@example.gov.in",
            phone="+91 9876543210",
            designation="Assistant Engineer",
        )
        own_status = self.client.get("/api/government/my-application/")
        self.assertEqual(own_status.status_code, 200)
        self.assertEqual(own_status.data["status"], application.status)

        another_user = User.objects.create_user(
            username="another-applicant",
            email="another-applicant@example.com",
            password="Strong-Test-Password-2026!",
        )
        self.authenticate(another_user)
        other_status = self.client.get("/api/government/my-application/")
        self.assertEqual(other_status.status_code, 200)
        self.assertEqual(other_status.data["status"], "not_submitted")
