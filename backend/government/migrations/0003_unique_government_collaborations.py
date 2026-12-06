from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [
        ("government", "0002_verification_application_details"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="governmentcollaboration",
            constraint=models.UniqueConstraint(
                fields=("department", "post"),
                condition=Q(suggestion__isnull=True),
                name="unique_department_post_collab",
            ),
        ),
        migrations.AddConstraint(
            model_name="governmentcollaboration",
            constraint=models.UniqueConstraint(
                fields=("department", "suggestion"),
                condition=Q(suggestion__isnull=False),
                name="unique_department_suggestion_collab",
            ),
        ),
    ]
