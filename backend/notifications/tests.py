from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from posts.models import Comment, Like, Post
from organizations.models import Organization, OrganizationVerificationRequest
from .models import Notification


User = get_user_model()


class NotificationIsolationTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner", password="safe-test-password")
        self.other = User.objects.create_user(username="other", password="safe-test-password")
        self.client.force_authenticate(user=self.owner)

    def test_list_is_scoped_to_authenticated_recipient(self):
        own = Notification.objects.create(
            recipient=self.owner,
            event_type=Notification.EventType.COMMENT,
            message="Your post received a comment.",
        )
        Notification.objects.create(
            recipient=self.other,
            event_type=Notification.EventType.LIKE,
            message="Another user's private notification.",
        )

        response = self.client.get("/api/notifications/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["results"]], [own.pk])
        self.assertNotIn("Another user's private notification.", str(response.data))

    def test_user_cannot_mark_another_users_notification_as_read(self):
        foreign = Notification.objects.create(
            recipient=self.other,
            event_type=Notification.EventType.LIKE,
            message="Private.",
        )

        response = self.client.patch(f"/api/notifications/{foreign.pk}/read/")

        self.assertEqual(response.status_code, 404)
        foreign.refresh_from_db()
        self.assertIsNone(foreign.read_at)

    def test_mark_all_read_only_changes_authenticated_users_rows(self):
        own = Notification.objects.create(
            recipient=self.owner,
            event_type=Notification.EventType.COMMENT,
            message="Own.",
        )
        foreign = Notification.objects.create(
            recipient=self.other,
            event_type=Notification.EventType.LIKE,
            message="Foreign.",
        )

        response = self.client.post("/api/notifications/read-all/")

        self.assertEqual(response.status_code, 200)
        own.refresh_from_db()
        foreign.refresh_from_db()
        self.assertIsNotNone(own.read_at)
        self.assertIsNone(foreign.read_at)

    def test_notifications_older_than_30_days_are_not_returned(self):
        old = Notification.objects.create(
            recipient=self.owner,
            event_type=Notification.EventType.COMMENT,
            message="Old notification.",
        )
        Notification.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - timedelta(days=31)
        )

        response = self.client.get("/api/notifications/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"], [])

    def test_like_creates_notification_for_post_owner_only(self):
        post = Post.objects.create(author=self.owner, caption="Test complaint")
        Like.objects.create(post=post, user=self.other)

        notification = Notification.objects.get(recipient=self.owner)
        self.assertEqual(notification.event_type, Notification.EventType.LIKE)
        self.assertEqual(notification.actor_id, self.other.pk)
        self.assertEqual(notification.metadata["post_id"], str(post.pk))


class NotificationEventSignalTests(APITestCase):
    def setUp(self):
        self.applicant = User.objects.create_user(
            username="applicant", email="applicant@example.org", password="safe-test-password"
        )
        self.admin = User.objects.create_superuser(
            username="designated-admin",
            email="resolvenet26@gmail.com",
            password="safe-test-password",
        )

    def test_comment_event_creates_notification_for_post_owner(self):
        post = Post.objects.create(author=self.applicant, caption="A public complaint")
        commenter = User.objects.create_user(username="commenter", password="safe-test-password")

        Comment.objects.create(post=post, author=commenter, text="I can help resolve this.")

        notification = Notification.objects.get(recipient=self.applicant)
        self.assertEqual(notification.event_type, Notification.EventType.COMMENT)
        self.assertEqual(notification.actor_id, commenter.pk)
        self.assertIn("commented", notification.message)

    def test_new_organization_request_notifies_designated_admin(self):
        application = OrganizationVerificationRequest.objects.create(
            applicant=self.applicant,
            organization_type=Organization.Type.COLLEGE,
            legal_name="Example College Trust",
            display_name="Example College",
            official_email="office@example.edu",
            contact_phone="+91 9876543210",
            representative_name="Principal Example",
            representative_designation="Principal",
            address="12 Institutional Road",
            city="Gorakhpur",
            state="Uttar Pradesh",
            supporting_document_path="organization-applications/test/registration.pdf",
            authority_document_path="organization-applications/test/authority.pdf",
        )

        notification = Notification.objects.get(recipient=self.admin)

        self.assertEqual(notification.event_type, Notification.EventType.VERIFICATION)
        self.assertEqual(notification.actor_id, self.applicant.pk)
        self.assertEqual(notification.metadata["application_id"], str(application.pk))
        self.assertEqual(notification.target_url, "/dashboard/organization-verification")

    def test_organization_decision_notifies_applicant(self):
        application = OrganizationVerificationRequest.objects.create(
            applicant=self.applicant,
            organization_type=Organization.Type.COLLEGE,
            legal_name="Example College Trust",
            display_name="Example College",
            official_email="office@example.edu",
            contact_phone="+91 9876543210",
            representative_name="Principal Example",
            representative_designation="Principal",
            address="12 Institutional Road",
            city="Gorakhpur",
            state="Uttar Pradesh",
            supporting_document_path="organization-applications/test/registration.pdf",
            authority_document_path="organization-applications/test/authority.pdf",
        )
        application.status = OrganizationVerificationRequest.Status.REJECTED
        application.save(update_fields=["status"])

        notification = Notification.objects.get(recipient=self.applicant)
        self.assertEqual(notification.event_type, Notification.EventType.VERIFICATION)
        self.assertIn("rejected", notification.message)
        self.assertEqual(notification.metadata["status"], "rejected")
