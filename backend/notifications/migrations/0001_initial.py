import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="Notification",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("event_type", models.CharField(choices=[("like", "Like"), ("comment", "Comment"), ("suggestion", "Suggestion"), ("suggestion_reply", "Suggestion reply"), ("suggestion_upvote", "Suggestion upvote"), ("department_assigned", "Department assigned"), ("government_status", "Government status"), ("official_response", "Official response"), ("collaboration", "Collaboration"), ("verification", "Verification")], db_index=True, max_length=32)),
                ("message", models.CharField(max_length=240)),
                ("target_url", models.CharField(blank=True, max_length=500)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("read_at", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("actor", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="notifications_sent", to=settings.AUTH_USER_MODEL)),
                ("recipient", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="resolvenet_notifications", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddIndex(model_name="notification", index=models.Index(fields=["recipient", "-created_at"], name="notif_recipient_date_idx")),
        migrations.AddIndex(model_name="notification", index=models.Index(fields=["recipient", "read_at"], name="notif_recipient_read_idx")),
    ]
