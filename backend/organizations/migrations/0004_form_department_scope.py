from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("organizations", "0003_form_builder_controls"),
    ]

    operations = [
        migrations.AddField(
            model_name="organizationform",
            name="department_label",
            field=models.CharField(blank=True, max_length=160),
        ),
    ]
