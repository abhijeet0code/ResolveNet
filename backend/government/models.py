import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Department(models.Model):
    """A government organisation verified and represented on ResolveNet."""
    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    official_website = models.URLField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    jurisdiction = models.CharField(max_length=180, blank=True)
    notification_email = models.EmailField(blank=True)
    organization = models.OneToOneField("organizations.Organization", null=True, blank=True, on_delete=models.SET_NULL, related_name="government_department")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.city}, {self.state})"


class GovernmentVerificationRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="government_verification_requests")
    # Nullable for new free-text applications; retained for existing records.
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.PROTECT, related_name="verification_requests")
    department_name = models.CharField(max_length=180, blank=True)
    applicant_name = models.CharField(max_length=120, blank=True)
    office_address = models.CharField(max_length=250, blank=True)
    district = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    official_email = models.EmailField()
    phone = models.CharField(max_length=20)
    designation = models.CharField(max_length=150)
    jurisdiction = models.CharField(max_length=180, blank=True)
    reason = models.TextField(blank=True)
    supporting_document_path = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_government_requests")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["user", "created_at"], name="gov_req_user_created_idx"),
            models.Index(fields=["status", "created_at"], name="gov_req_status_created_idx"),
        ]

    def __str__(self):
        return f"{self.user_id} → {self.department_name or self.department_id} ({self.status})"


class DepartmentMembership(models.Model):
    class AccessLevel(models.TextChoices):
        MEMBER = "member", "Official"
        MANAGER = "manager", "Department Manager"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="government_memberships")
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="memberships")
    designation = models.CharField(max_length=150)
    access_level = models.CharField(max_length=20, choices=AccessLevel.choices, default=AccessLevel.MEMBER)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "department"], name="unique_gov_department_membership")]

    def __str__(self):
        return f"{self.user_id} @ {self.department_id}"


class PostDepartmentAssignment(models.Model):
    class Status(models.TextChoices):
        REGISTERED = "registered", "Registered"
        UNDER_REVIEW = "under_review", "Under review"
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        IGNORED = "ignored", "Ignored"
        REJECTED = "rejected", "Rejected"

    post = models.ForeignKey("posts.Post", on_delete=models.CASCADE, related_name="department_assignments")
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="complaint_assignments")
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_complaint_assignments")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REGISTERED, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["post", "department"], name="unique_post_department_assignment")]
        ordering = ["-created_at"]


class ComplaintStatusHistory(models.Model):
    assignment = models.ForeignKey(PostDepartmentAssignment, on_delete=models.CASCADE, related_name="history")
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    previous_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20, choices=PostDepartmentAssignment.Status.choices)
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class GovernmentCollaboration(models.Model):
    class Status(models.TextChoices):
        PROPOSED = "proposed", "Proposed"
        ACCEPTED = "accepted", "Accepted"
        PLANNING = "planning", "Planning"
        IMPLEMENTATION = "implementation", "Implementation"
        COMPLETED = "completed", "Completed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="collaborations")
    post = models.ForeignKey("posts.Post", on_delete=models.CASCADE, related_name="government_collaborations")
    suggestion = models.ForeignKey("posts.Suggestion", null=True, blank=True, on_delete=models.SET_NULL, related_name="government_collaborations")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="government_collaborations")
    title = models.CharField(max_length=200)
    description = models.TextField(max_length=4000)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PROPOSED, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["department", "post"], condition=Q(suggestion__isnull=True), name="unique_department_post_collab"),
            models.UniqueConstraint(fields=["department", "suggestion"], condition=Q(suggestion__isnull=False), name="uniq_dept_suggestion_collab"),
        ]


class OfficialResponse(models.Model):
    assignment = models.ForeignKey(PostDepartmentAssignment, on_delete=models.CASCADE, related_name="official_responses")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    body = models.TextField(max_length=3000)
    is_pinned = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_pinned", "-created_at"]


class DepartmentFollow(models.Model):
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="followers")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="followed_departments")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["department", "user"], name="unique_department_follow")]


class OfficialFollow(models.Model):
    official = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="official_followers")
    follower = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="following_officials")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["official", "follower"], name="unique_official_follow")]


class GovernmentAuditLog(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=80, db_index=True)
    target_type = models.CharField(max_length=80)
    target_id = models.CharField(max_length=80)
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
