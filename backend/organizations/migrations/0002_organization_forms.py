import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("organizations", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="OrganizationForm",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("title", models.CharField(max_length=180)),
                ("description", models.TextField(blank=True, max_length=2000)),
                ("visibility", models.CharField(choices=[("public", "Public analytics"), ("private", "Organization-only analytics")], default="private", max_length=10)),
                ("status", models.CharField(choices=[("draft", "Draft"), ("published", "Published"), ("closed", "Closed"), ("archived", "Archived")], db_index=True, default="draft", max_length=12)),
                ("allow_submissions", models.BooleanField(default=True)),
                ("closes_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_organization_forms", to=settings.AUTH_USER_MODEL)),
                ("organization", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="forms", to="organizations.organization")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="OrganizationFormQuestion",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("prompt", models.CharField(max_length=300)),
                ("help_text", models.CharField(blank=True, max_length=500)),
                ("question_type", models.CharField(choices=[("short_text", "Short answer"), ("long_text", "Paragraph"), ("single_choice", "Multiple choice"), ("multiple_choice", "Checkboxes"), ("dropdown", "Dropdown"), ("email", "Email"), ("number", "Number"), ("rating", "Rating"), ("date", "Date"), ("description", "Section / description")], max_length=20)),
                ("options", models.JSONField(blank=True, default=list)),
                ("is_required", models.BooleanField(default=False)),
                ("position", models.PositiveSmallIntegerField(default=0)),
                ("rating_min", models.PositiveSmallIntegerField(default=1)),
                ("rating_max", models.PositiveSmallIntegerField(default=5)),
                ("form", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="questions", to="organizations.organizationform")),
            ],
            options={"ordering": ["position", "id"]},
        ),
        migrations.CreateModel(
            name="AnonymousFormResponse",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("answers", models.JSONField()),
                ("submitted_at", models.DateTimeField(auto_now_add=True)),
                ("form", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="responses", to="organizations.organizationform")),
            ],
            options={"ordering": ["-submitted_at"]},
        ),
        migrations.AddIndex(model_name="organizationform", index=models.Index(fields=["organization", "status"], name="org_form_org_status_idx")),
        migrations.AddConstraint(model_name="organizationformquestion", constraint=models.UniqueConstraint(fields=("form", "position"), name="unique_org_form_question_position")),
        migrations.AddConstraint(model_name="organizationformquestion", constraint=models.CheckConstraint(condition=models.Q(("rating_min__gte", 1), ("rating_max__lte", 10), ("rating_min__lte", models.F("rating_max"))), name="valid_org_form_rating_range")),
        migrations.AddIndex(model_name="anonymousformresponse", index=models.Index(fields=["form", "submitted_at"], name="org_form_response_date_idx")),
    ]
