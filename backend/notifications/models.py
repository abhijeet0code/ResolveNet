from django.conf import settings
from django.db import models


class Notification(models.Model):
    class EventType(models.TextChoices):
        LIKE = "like", "Like"
        COMMENT = "comment", "Comment"
        SUGGESTION = "suggestion", "Suggestion"
        SUGGESTION_REPLY = "suggestion_reply", "Suggestion reply"
        SUGGESTION_UPVOTE = "suggestion_upvote", "Suggestion upvote"
        DEPARTMENT_ASSIGNED = "department_assigned", "Department assigned"
        GOVERNMENT_STATUS = "government_status", "Government status"
        OFFICIAL_RESPONSE = "official_response", "Official response"
        COLLABORATION = "collaboration", "Collaboration"
        VERIFICATION = "verification", "Verification"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="resolvenet_notifications",
        db_index=True,
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications_sent",
    )
    event_type = models.CharField(max_length=32, choices=EventType.choices, db_index=True)
    message = models.CharField(max_length=240)
    target_url = models.CharField(max_length=500, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "-created_at"], name="notif_recipient_date_idx"),
            models.Index(fields=["recipient", "read_at"], name="notif_recipient_read_idx"),
        ]

    def __str__(self):
        return f"{self.event_type} → {self.recipient_id}"
