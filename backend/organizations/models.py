import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Organization(models.Model):
    class Type(models.TextChoices):
        GOVERNMENT = "government", "Government department"
        COLLEGE = "college", "College"
        UNIVERSITY = "university", "University"
        INDUSTRY = "industry", "Industry"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization_type = models.CharField(max_length=20, choices=Type.choices, db_index=True)
    legal_name = models.CharField(max_length=200)
    display_name = models.CharField(max_length=200)
    registration_number = models.CharField(max_length=100, blank=True)
    official_website = models.URLField(max_length=300, blank=True)
    official_email_domain = models.CharField(max_length=190, blank=True)
    address = models.CharField(max_length=300)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default="India")
    verification_reference = models.CharField(max_length=160, blank=True)
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    verified_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_name"]
        indexes = [models.Index(fields=["organization_type", "is_verified", "is_active"], name="org_type_verified_active_idx")]
        constraints = [models.UniqueConstraint(fields=["organization_type", "registration_number"], condition=~Q(registration_number=""), name="unique_org_registration_per_type")]

    def __str__(self):
        return self.display_name


class OrganizationMembership(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="organization_memberships")
    designation = models.CharField(max_length=150)
    is_primary_contact = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organization", "user"], name="unique_org_user_membership"),
            models.UniqueConstraint(fields=["user"], condition=Q(is_primary_contact=True, is_active=True), name="one_active_primary_org_contact"),
        ]

    def __str__(self):
        return f"{self.user_id} @ {self.organization_id}"


class OrganizationVerificationRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="organization_verification_requests")
    organization_type = models.CharField(max_length=20, choices=Organization.Type.choices, db_index=True)
    legal_name = models.CharField(max_length=200)
    display_name = models.CharField(max_length=200)
    registration_number = models.CharField(max_length=100, blank=True)
    official_website = models.URLField(max_length=300, blank=True)
    official_email = models.EmailField()
    contact_phone = models.CharField(max_length=20)
    representative_name = models.CharField(max_length=120)
    representative_designation = models.CharField(max_length=150)
    address = models.CharField(max_length=300)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default="India")
    # Type-specific evidence: e.g. UGC/AICTE/affiliation, CIN/LLPIN/GSTIN,
    # government order/reference. Never returned by public profile serializers.
    verification_data = models.JSONField(default=dict)
    supporting_document_path = models.CharField(max_length=500)
    authority_document_path = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_organization_requests")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(fields=["applicant"], condition=Q(status="pending"), name="one_pending_org_request_per_user"),
        ]
        indexes = [models.Index(fields=["status", "organization_type", "created_at"], name="org_req_status_type_idx")]

    def __str__(self):
        return f"{self.display_name} ({self.status})"
