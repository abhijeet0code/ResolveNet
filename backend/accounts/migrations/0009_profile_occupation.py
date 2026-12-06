from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0008_revokedjwt"),
    ]

    operations = [
        migrations.AddField(
            model_name="profile",
            name="occupation",
            field=models.CharField(
                choices=[
                    ("citizen", "Citizen"),
                    ("student", "Student"),
                    ("government_official", "Government Official"),
                    ("private_sector", "Private Sector"),
                    ("self_employed", "Self-employed"),
                    ("other", "Other"),
                ],
                default="citizen",
                max_length=30,
            ),
        ),
    ]
