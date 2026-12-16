from unittest.mock import patch

from django.core import mail
from django.test import SimpleTestCase, override_settings

from .notifications import notify_verification_admins


class VerificationEmailNotificationTests(SimpleTestCase):
    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
        EMAIL_HOST_USER="resolvenet@example.com",
        EMAIL_HOST_PASSWORD="test-app-password",
        DEFAULT_FROM_EMAIL="resolvenet@example.com",
    )
    @patch("government.notifications.send_mail", return_value=1)
    def test_notification_targets_all_three_designated_reviewers(self, send):
        delivered = notify_verification_admins("New application", "Review request 123.")

        self.assertTrue(delivered)
        send.assert_called_once()
        kwargs = send.call_args.kwargs
        self.assertEqual(
            set(kwargs["recipient_list"]),
            {"abhijeetsingh2305k@gmail.com", "abhijeetsingh0code@gmail.com", "resolvenet26@gmail.com"},
        )
        self.assertIn("[ResolveNet]", kwargs["subject"])
        self.assertFalse(kwargs["fail_silently"])

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
        EMAIL_HOST_USER="",
        EMAIL_HOST_PASSWORD="",
    )
    @patch("government.notifications.send_mail")
    def test_console_backend_is_not_reported_as_email_delivery(self, send):
        delivered = notify_verification_admins("New application", "Review request 123.")

        self.assertFalse(delivered)
        send.assert_not_called()


class VerificationEmailDeliveryBackendTests(SimpleTestCase):
    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        EMAIL_HOST_USER="resolvenet@example.com",
        EMAIL_HOST_PASSWORD="test-app-password",
        DEFAULT_FROM_EMAIL="resolvenet@example.com",
    )
    def test_django_email_backend_delivers_to_all_three_admin_recipients(self):
        mail.outbox.clear()

        delivered = notify_verification_admins(
            "New organization verification application",
            "A citizen submitted an application for admin review.",
        )

        self.assertTrue(delivered)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            set(mail.outbox[0].to),
            {
                "abhijeetsingh2305k@gmail.com",
                "abhijeetsingh0code@gmail.com",
                "resolvenet26@gmail.com",
            },
        )
        self.assertIn("[ResolveNet]", mail.outbox[0].subject)
