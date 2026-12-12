import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="Organization",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("organization_type", models.CharField(choices=[("government", "Government department"), ("college", "College"), ("university", "University"), ("industry", "Industry")], db_index=True, max_length=20)),
                ("legal_name", models.CharField(max_length=200)),
                ("display_name", models.CharField(max_length=200)),
                ("registration_number", models.CharField(blank=True, max_length=100)),
                ("official_website", models.URLField(blank=True, max_length=300)),
                ("official_email_domain", models.CharField(blank=True, max_length=190)),
                ("address", models.CharField(max_length=300)),
                ("city", models.CharField(max_length=100)),
                ("state", models.CharField(max_length=100)),
                ("country", models.CharField(default="India", max_length=100)),
                ("verification_reference", models.CharField(blank=True, max_length=160)),
                ("is_verified", models.BooleanField(default=False)),
                ("is_active", models.BooleanField(default=True)),
                ("verified_at", models.DateTimeField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["display_name"]},
        ),
        migrations.CreateModel(
            name="OrganizationVerificationRequest",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("organization_type", models.CharField(choices=[("government", "Government department"), ("college", "College"), ("university", "University"), ("industry", "Industry")], db_index=True, max_length=20)),
                ("legal_name", models.CharField(max_length=200)),
                ("display_name", models.CharField(max_length=200)),
                ("registration_number", models.CharField(blank=True, max_length=100)),
                ("official_website", models.URLField(blank=True, max_length=300)),
                ("official_email", models.EmailField(max_length=254)),
                ("contact_phone", models.CharField(max_length=20)),
                ("representative_name", models.CharField(max_length=120)),
                ("representative_designation", models.CharField(max_length=150)),
                ("address", models.CharField(max_length=300)),
                ("city", models.CharField(max_length=100)),
                ("state", models.CharField(max_length=100)),
                ("country", models.CharField(default="India", max_length=100)),
                ("verification_data", models.JSONField(default=dict)),
                ("supporting_document_path", models.CharField(max_length=500)),
                ("authority_document_path", models.CharField(blank=True, max_length=500)),
                ("status", models.CharField(choices=[("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected"), ("withdrawn", "Withdrawn")], db_index=True, default="pending", max_length=20)),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("review_note", models.CharField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("applicant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="organization_verification_requests", to=settings.AUTH_USER_MODEL)),
                ("reviewed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="reviewed_organization_requests", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["created_at"]},
        ),
        migrations.CreateModel(
            name="OrganizationMembership",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("designation", models.CharField(max_length=150)),
                ("is_primary_contact", models.BooleanField(default=False)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("organization", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="memberships", to="organizations.organization")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="organization_memberships", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.AddIndex(model_name="organization", index=models.Index(fields=["organization_type", "is_verified", "is_active"], name="org_type_verified_active_idx")),
        migrations.AddConstraint(model_name="organization", constraint=models.UniqueConstraint(condition=~models.Q(("registration_number", "")), fields=("organization_type", "registration_number"), name="unique_org_registration_per_type")),
        migrations.AddConstraint(model_name="organizationmembership", constraint=models.UniqueConstraint(fields=("organization", "user"), name="unique_org_user_membership")),
        migrations.AddConstraint(model_name="organizationmembership", constraint=models.UniqueConstraint(condition=models.Q(("is_active", True), ("is_primary_contact", True)), fields=("user",), name="one_active_primary_org_contact")),
        migrations.AddConstraint(model_name="organizationverificationrequest", constraint=models.UniqueConstraint(condition=models.Q(("status", "pending")), fields=("applicant",), name="one_pending_org_request_per_user")),
        migrations.AddIndex(model_name="organizationverificationrequest", index=models.Index(fields=["status", "organization_type", "created_at"], name="org_req_status_type_idx")),
    ]
