from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("organizations", "0002_organization_forms"),
    ]

    operations = [
        migrations.AddField(
            model_name="organizationform",
            name="max_responses",
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="organizationform",
            name="confirmation_message",
            field=models.CharField(
                default="Thank you. Your response has been submitted.",
                max_length=500,
            ),
        ),
        migrations.AddField(
            model_name="organizationform",
            name="response_retention_days",
            field=models.PositiveSmallIntegerField(default=365),
        ),
        migrations.AddField(
            model_name="organizationformquestion",
            name="validation",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="organizationformquestion",
            name="show_if",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AlterField(
            model_name="organizationformquestion",
            name="question_type",
            field=models.CharField(
                choices=[
                    ("short_text", "Short answer"),
                    ("name", "Name"),
                    ("long_text", "Paragraph"),
                    ("single_choice", "Multiple choice"),
                    ("multiple_choice", "Checkboxes"),
                    ("dropdown", "Dropdown"),
                    ("email", "Email"),
                    ("number", "Number"),
                    ("rating", "Rating"),
                    ("date", "Date"),
                    ("description", "Section / description"),
                    ("bullet_list", "Bullet list"),
                ],
                max_length=20,
            ),
        ),
    ]
