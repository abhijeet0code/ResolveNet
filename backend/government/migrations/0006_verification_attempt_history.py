from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("government", "0005_backfill_verified_organizations"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="governmentverificationrequest",
            name="one_pending_gov_request_per_user",
        ),
        migrations.AddIndex(
            model_name="governmentverificationrequest",
            index=models.Index(fields=["user", "created_at"], name="gov_req_user_created_idx"),
        ),
        migrations.AddIndex(
            model_name="governmentverificationrequest",
            index=models.Index(fields=["status", "created_at"], name="gov_req_status_created_idx"),
        ),
    ]
