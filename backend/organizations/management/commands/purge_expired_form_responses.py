from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from organizations.models import AnonymousFormResponse, OrganizationForm


class Command(BaseCommand):
    help = "Delete anonymous organization-form responses after each form's configured retention period."

    def handle(self, *args, **options):
        now = timezone.now()
        deleted_total = 0
        for form_id, retention_days in OrganizationForm.objects.values_list("id", "response_retention_days").iterator():
            cutoff = now - timedelta(days=retention_days)
            deleted, _details = AnonymousFormResponse.objects.filter(
                form_id=form_id,
                submitted_at__lt=cutoff,
            ).delete()
            deleted_total += deleted
        self.stdout.write(self.style.SUCCESS(
            f"Deleted {deleted_total} expired anonymous form records."
        ))
