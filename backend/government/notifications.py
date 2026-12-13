import logging

from django.conf import settings
from django.core.mail import send_mail

from .permissions import RESOLVENET_SUPERADMIN_EMAILS


logger = logging.getLogger(__name__)


def notify_verification_admins(subject, message):
    """Send verification alerts to the explicitly configured ResolveNet reviewers.

    Delivery requires Gmail SMTP credentials supplied through deployment secrets.
    The console backend is deliberately treated as non-delivery and logged clearly.
    """
    recipients = sorted(RESOLVENET_SUPERADMIN_EMAILS)
    backend = getattr(settings, "EMAIL_BACKEND", "")
    if "console.EmailBackend" in backend or not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD:
        logger.error(
            "Verification email was not delivered: configure EMAIL_HOST_USER and "
            "EMAIL_HOST_PASSWORD (Gmail app password) in the deployment environment."
        )
        return False
    try:
        delivered = send_mail(
            subject=f"[ResolveNet] {subject}",
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipients,
            fail_silently=False,
        )
        if delivered != 1:
            logger.error("Verification email backend reported no delivered message.")
            return False
        return True
    except Exception:
        logger.exception("Unable to deliver ResolveNet verification notification email.")
        return False
