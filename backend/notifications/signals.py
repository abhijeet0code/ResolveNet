from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .models import Notification


def _notify(recipient_id, event_type, message, actor=None, target_url="", metadata=None):
    if not recipient_id or (actor is not None and actor.pk == recipient_id):
        return
    Notification.objects.create(
        recipient_id=recipient_id, actor=actor, event_type=event_type,
        message=message[:240], target_url=target_url[:500], metadata=metadata or {},
    )


@receiver(post_save, sender="posts.Like")
def notify_post_like(sender, instance, created, **kwargs):
    if created:
        _notify(instance.post.author_id, Notification.EventType.LIKE, "Someone liked your post.",
                actor=instance.user, target_url=f"/dashboard/posts/{instance.post_id}",
                metadata={"post_id": str(instance.post_id)})


@receiver(post_save, sender="posts.Comment")
def notify_post_comment(sender, instance, created, **kwargs):
    if created:
        _notify(instance.post.author_id, Notification.EventType.COMMENT, "commented on your post.",
                actor=instance.author, target_url=f"/dashboard/posts/{instance.post_id}",
                metadata={"post_id": str(instance.post_id), "comment_id": str(instance.pk)})


@receiver(post_save, sender="posts.Suggestion")
def notify_suggestion(sender, instance, created, **kwargs):
    if created:
        recipient_id = instance.parent.author_id if instance.parent_id else instance.post.author_id
        event = Notification.EventType.SUGGESTION_REPLY if instance.parent_id else Notification.EventType.SUGGESTION
        message = "replied to your suggestion." if instance.parent_id else "posted a suggestion on your complaint."
        _notify(recipient_id, event, message, actor=instance.author,
                target_url=f"/dashboard/posts/{instance.post_id}",
                metadata={"post_id": str(instance.post_id), "suggestion_id": str(instance.pk)})


@receiver(post_save, sender="government.PostDepartmentAssignment")
def notify_department_assignment(sender, instance, created, **kwargs):
    if created:
        _notify(instance.post.author_id, Notification.EventType.DEPARTMENT_ASSIGNED,
                f"{instance.department.name} has been assigned to your complaint.", target_url=f"/dashboard/posts/{instance.post_id}",
                metadata={"post_id": str(instance.post_id), "department_id": instance.department_id})
        for membership in instance.department.memberships.filter(
            is_active=True, user__is_active=True
        ).select_related("user"):
            _notify(membership.user_id, Notification.EventType.DEPARTMENT_ASSIGNED,
                    "A new complaint has been assigned to your department.",
                    actor=instance.assigned_by, target_url="/dashboard/government",
                    metadata={"post_id": str(instance.post_id), "department_id": instance.department_id})


@receiver(post_save, sender="government.ComplaintStatusHistory")
def notify_government_status(sender, instance, created, **kwargs):
    if created:
        _notify(instance.assignment.post.author_id, Notification.EventType.GOVERNMENT_STATUS,
                f"The department updated your complaint to: {instance.get_new_status_display()}.",
                actor=instance.changed_by, target_url=f"/dashboard/posts/{instance.assignment.post_id}",
                metadata={"post_id": str(instance.assignment.post_id), "status": instance.new_status})


@receiver(post_save, sender="government.OfficialResponse")
def notify_official_response(sender, instance, created, **kwargs):
    if created:
        _notify(instance.assignment.post.author_id, Notification.EventType.OFFICIAL_RESPONSE,
                "responded to your complaint.", actor=instance.author,
                target_url=f"/dashboard/posts/{instance.assignment.post_id}",
                metadata={"post_id": str(instance.assignment.post_id), "assignment_id": instance.assignment_id})


@receiver(pre_save, sender="government.GovernmentCollaboration")
def remember_collaboration_status(sender, instance, **kwargs):
    instance._previous_status = (
        sender.objects.filter(pk=instance.pk).values_list("status", flat=True).first()
        if instance.pk else None
    )


@receiver(post_save, sender="government.GovernmentCollaboration")
def notify_collaboration(sender, instance, created, **kwargs):
    if created or getattr(instance, "_previous_status", None) != instance.status:
        _notify(instance.post.author_id, Notification.EventType.COLLABORATION,
                f"{instance.department.name} updated a collaboration: {instance.get_status_display()}.",
                actor=instance.created_by, target_url=f"/dashboard/posts/{instance.post_id}",
                metadata={"post_id": str(instance.post_id), "collaboration_id": str(instance.pk), "status": instance.status})
        if instance.suggestion_id:
            _notify(instance.suggestion.author_id, Notification.EventType.COLLABORATION,
                    f"{instance.department.name} updated the collaboration on your suggestion: {instance.get_status_display()}.",
                    actor=instance.created_by, target_url=f"/dashboard/posts/{instance.post_id}",
                    metadata={"post_id": str(instance.post_id), "suggestion_id": str(instance.suggestion_id),
                              "collaboration_id": str(instance.pk), "status": instance.status})


@receiver(pre_save, sender="government.GovernmentVerificationRequest")
def remember_government_verification_status(sender, instance, **kwargs):
    instance._previous_status = (
        sender.objects.filter(pk=instance.pk).values_list("status", flat=True).first()
        if instance.pk else None
    )


@receiver(post_save, sender="government.GovernmentVerificationRequest")
def notify_government_verification(sender, instance, created, **kwargs):
    previous = getattr(instance, "_previous_status", None)
    if not created and previous != instance.status and instance.status != "pending":
        _notify(instance.user_id, Notification.EventType.VERIFICATION,
                f"Your government verification application was {instance.get_status_display().lower()}.",
                target_url="/dashboard/government",
                metadata={"application_id": instance.pk, "status": instance.status})


@receiver(pre_save, sender="organizations.OrganizationVerificationRequest")
def remember_organization_verification_status(sender, instance, **kwargs):
    instance._previous_status = (
        sender.objects.filter(pk=instance.pk).values_list("status", flat=True).first()
        if instance.pk else None
    )


@receiver(post_save, sender="organizations.OrganizationVerificationRequest")
def notify_organization_submission_to_admins(sender, instance, created, **kwargs):
    if not created:
        return
    from django.contrib.auth import get_user_model
    from government.permissions import RESOLVENET_SUPERADMIN_EMAILS

    admin_ids = get_user_model().objects.filter(
        is_active=True, is_staff=True, is_superuser=True,
        email__in=RESOLVENET_SUPERADMIN_EMAILS,
    ).values_list("pk", flat=True)
    for admin_id in admin_ids:
        _notify(
            admin_id, Notification.EventType.VERIFICATION,
            f"New {instance.get_organization_type_display()} verification request from {instance.representative_name}.",
            actor=instance.applicant,
            target_url="/dashboard/organization-verification",
            metadata={"application_id": str(instance.pk), "status": instance.status},
        )


@receiver(post_save, sender="government.GovernmentVerificationRequest")
def notify_government_submission_to_admins(sender, instance, created, **kwargs):
    if not created:
        return
    from django.contrib.auth import get_user_model
    from government.permissions import RESOLVENET_SUPERADMIN_EMAILS

    admin_ids = get_user_model().objects.filter(
        is_active=True, is_staff=True, is_superuser=True,
        email__in=RESOLVENET_SUPERADMIN_EMAILS,
    ).values_list("pk", flat=True)
    for admin_id in admin_ids:
        _notify(
            admin_id, Notification.EventType.VERIFICATION,
            f"New government verification request from {instance.user.username}.",
            actor=instance.user,
            target_url="/dashboard/government",
            metadata={"application_id": str(instance.pk), "status": instance.status},
        )


@receiver(post_save, sender="organizations.OrganizationVerificationRequest")
def notify_organization_verification(sender, instance, created, **kwargs):
    previous = getattr(instance, "_previous_status", None)
    if not created and previous != instance.status and instance.status != "pending":
        _notify(instance.applicant_id, Notification.EventType.VERIFICATION,
                f"Your organization verification application was {instance.get_status_display().lower()}.",
                target_url="/dashboard/organization-verification",
                metadata={"application_id": str(instance.pk), "status": instance.status})


@receiver(post_save, sender="posts.SuggestionUpvote")
def notify_suggestion_upvote(sender, instance, created, **kwargs):
    if created:
        suggestion = instance.suggestion
        _notify(suggestion.author_id, Notification.EventType.SUGGESTION_UPVOTE,
                "upvoted your suggestion.", actor=instance.user,
                target_url=f"/dashboard/posts/{suggestion.post_id}",
                metadata={"post_id": str(suggestion.post_id), "suggestion_id": str(suggestion.pk)})
