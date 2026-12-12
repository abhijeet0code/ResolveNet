import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("government", "0003_unique_government_collaborations"),
        ("organizations", "0002_organization_forms"),
    ]

    operations = [
        migrations.AddField(
            model_name="department",
            name="organization",
            field=models.OneToOneField(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="government_department",
                to="organizations.organization",
            ),
        ),
    ]
