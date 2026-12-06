import re
import uuid

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import permissions, status
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.jwt_authentication import ResolveNetJWTAuthentication
from accounts.models import Profile
from feedback_main.supabase_storage import supabase
from .models import Department, DepartmentMembership, GovernmentVerificationRequest, GovernmentAuditLog
from .permissions import IsResolveNetSuperAdmin
from .serializers import DepartmentSerializer


class GovernmentApplicationThrottle(ScopedRateThrottle):
    scope = "government_application"


class GovernmentApplicationIPThrottle(SimpleRateThrottle):
    """Limit bursts from one network address even when multiple accounts are used."""

    scope = "government_application_ip"

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


User = get_user_model()

PRIVATE_DOCUMENT_BUCKET = "verification-documents"
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024
ALLOWED_DOCUMENT_TYPES = {"application/pdf", "image/jpeg", "image/png"}


def _audit(request, action, target, metadata=None):
    GovernmentAuditLog.objects.create(
        actor=request.user,
        action=action,
        target_type=target.__class__.__name__,
        target_id=str(target.pk),
        metadata=metadata or {},
        ip_address=request.META.get("REMOTE_ADDR"),
    )


def _upload_authorisation_document(upload, user_id):
    if not upload:
        raise ValidationError({"supporting_document": "Upload the signed authorisation document."})
    if upload.size > MAX_DOCUMENT_BYTES:
        raise ValidationError({"supporting_document": "The document must be 5 MB or smaller."})
    if upload.content_type not in ALLOWED_DOCUMENT_TYPES:
        raise ValidationError({"supporting_document": "Only PDF, JPG or PNG documents are accepted."})
    extension = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png"}[upload.content_type]
    upload.seek(0)
    header = upload.read(8)
    valid_signatures = {
        "application/pdf": header.startswith(b"%PDF-"),
        "image/jpeg": header.startswith(bytes([255, 216, 255])),
        "image/png": header.startswith(bytes([137, 80, 78, 71, 13, 10, 26, 10])),
    }
    if not valid_signatures[upload.content_type]:
        raise ValidationError({"supporting_document": "The uploaded file content does not match its declared format."})
    path = f"applications/{user_id}/{uuid.uuid4().hex}{extension}"
    upload.seek(0)
    supabase.storage.from_(PRIVATE_DOCUMENT_BUCKET).upload(
        path=path,
        file=upload.read(),
        file_options={"content-type": upload.content_type, "upsert": "false"},
    )
    return path


def _department_for_approval(application):
    name = application.department_name.strip()
    department = Department.objects.filter(name__iexact=name).first()
    if department:
        if not department.is_active:
            department.is_active = True
            department.save(update_fields=["is_active"])
        return department
    base_slug = slugify(name)[:170] or f"department-{uuid.uuid4().hex[:8]}"
    slug = base_slug
    while Department.objects.filter(slug=slug).exists():
        slug = f"{base_slug[:180]}-{uuid.uuid4().hex[:6]}"
    return Department.objects.create(
        name=name,
        slug=slug,
        jurisdiction=application.jurisdiction,
        city=application.district,
        state=application.state,
        is_active=True,
    )


class VerifiedDepartmentListView(APIView):
    authentication_classes = [ResolveNetJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        departments = Department.objects.filter(
            is_active=True,
            memberships__is_active=True,
            memberships__user__is_active=True,
        ).annotate(
            complaint_count=Count("complaint_assignments", distinct=True)
        ).distinct()
        return Response(DepartmentSerializer(departments, many=True).data)


class GovernmentApplicationSubmitView(APIView):
    authentication_classes = [ResolveNetJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [GovernmentApplicationThrottle, GovernmentApplicationIPThrottle]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        if not request.user.is_active or request.user.is_superuser:
            raise PermissionDenied("This account cannot submit a government application.")
        admin_email = (getattr(settings, "GOVERNMENT_ADMIN_EMAIL", "") or "").strip()
        configured_admins = User.objects.filter(
            is_active=True,
            is_superuser=True,
            email__iexact=admin_email,
        )
        if not admin_email or configured_admins.count() != 1:
            return Response(
                {"detail": "Government verification is temporarily unavailable because the designated administrator is not configured correctly."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if DepartmentMembership.objects.filter(user=request.user, is_active=True).exists():
            raise ValidationError({"detail": "This account already has an active government membership."})
        if GovernmentVerificationRequest.objects.filter(user=request.user, status=GovernmentVerificationRequest.Status.PENDING).exists():
            raise ValidationError({"detail": "You already have a pending verification request."})

        department_name = str(request.data.get("department_name", "")).strip()
        applicant_name = str(request.data.get("applicant_name", "")).strip()
        office_address = str(request.data.get("office_address", "")).strip()
        district = str(request.data.get("district", "")).strip()
        state_name = str(request.data.get("state", "")).strip()
        official_email = str(request.data.get("official_email", "")).strip().lower()
        phone = str(request.data.get("phone", "")).strip()
        designation = str(request.data.get("designation", "")).strip()
        jurisdiction = str(request.data.get("jurisdiction", "")).strip()
        reason = str(request.data.get("reason", "")).strip()

        errors = {}
        if not department_name or len(department_name) > 180:
            errors["department_name"] = "Enter the full department name (maximum 180 characters)."
        if not applicant_name or len(applicant_name) > 120:
            errors["applicant_name"] = "Enter your full name as shown on your official authorisation."
        if len(office_address) < 10 or len(office_address) > 250:
            errors["office_address"] = "Enter the complete office address (10–250 characters)."
        if not district or len(district) > 100:
            errors["district"] = "Enter the district."
        if not state_name or len(state_name) > 100:
            errors["state"] = "Enter the state."
        try:
            validate_email(official_email)
        except DjangoValidationError:
            errors["official_email"] = "Enter a valid official email address."
        if len(official_email) > 254:
            errors["official_email"] = "The official email address is too long."
        if not re.fullmatch(r"\+?[0-9][0-9\s()-]{5,18}[0-9]", phone):
            errors["phone"] = "Enter a valid contact number including country code if needed."
        if not designation or len(designation) > 150:
            errors["designation"] = "Enter your official designation."
        if len(reason) < 30 or len(reason) > 2000:
            errors["reason"] = "Explain your responsibilities and reason for requesting access (30–2000 characters)."
        if errors:
            raise ValidationError(errors)

        document_path = _upload_authorisation_document(request.FILES.get("supporting_document"), request.user.pk)
        try:
            with transaction.atomic():
                application = GovernmentVerificationRequest.objects.create(
                    user=request.user,
                    department_name=department_name,
                    applicant_name=applicant_name,
                    office_address=office_address,
                    district=district,
                    state=state_name,
                    official_email=official_email,
                    phone=phone,
                    designation=designation,
                    jurisdiction=jurisdiction,
                    reason=reason,
                    supporting_document_path=document_path,
                )
                _audit(request, "government.application_submitted", application, {
                    "department_name": department_name,
                    "district": district,
                    "state": state_name,
                })
        except Exception as exc:
            try:
                supabase.storage.from_(PRIVATE_DOCUMENT_BUCKET).remove([document_path])
            except Exception:
                pass
            if isinstance(exc, IntegrityError) and GovernmentVerificationRequest.objects.filter(
                user=request.user, status=GovernmentVerificationRequest.Status.PENDING
            ).exists():
                raise ValidationError({"detail": "You already have a pending verification request."})
            raise

        if admin_email:
            send_mail(
                "ResolveNet: government verification request",
                (
                    f"A government verification request needs your review.\n\n"
                    f"Applicant: {applicant_name} (ResolveNet account: {request.user.email})\n"
                    f"Department: {department_name}\nDesignation: {designation}\n"
                    f"Official email: {official_email}\nContact: {phone}\n"
                    f"Office: {office_address}, {district}, {state_name}\n"
                    f"Jurisdiction: {jurisdiction or 'Not provided'}\n"
                    "Sign in to ResolveNet with your Super Admin account and open Government Workspace to review the private authorisation document."
                ),
                settings.DEFAULT_FROM_EMAIL,
                [admin_email],
                fail_silently=True,
            )
        return Response({"id": application.id, "status": application.status, "message": "Your request has been submitted for manual review."}, status=status.HTTP_201_CREATED)


class AdminVerificationQueueView(APIView):
    authentication_classes = [ResolveNetJWTAuthentication]
    permission_classes = [IsResolveNetSuperAdmin]

    def get(self, request):
        state = request.query_params.get("status", "pending")
        qs = GovernmentVerificationRequest.objects.select_related("user", "department").order_by("created_at")
        if state in GovernmentVerificationRequest.Status.values:
            qs = qs.filter(status=state)
        results = []
        for item in qs:
            document_url = None
            if item.supporting_document_path:
                try:
                    signed = supabase.storage.from_(PRIVATE_DOCUMENT_BUCKET).create_signed_url(item.supporting_document_path, 600)
                    document_url = signed.get("signedURL") or signed.get("signedUrl")
                    if document_url and document_url.startswith("/"):
                        document_url = f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1{document_url}"
                except Exception:
                    document_url = None
            results.append({
                "id": item.id,
                "user_id": item.user_id,
                "email": item.user.email,
                "applicant_name": item.applicant_name,
                "department_name": item.department_name or (item.department.name if item.department else ""),
                "official_email": item.official_email,
                "phone": item.phone,
                "designation": item.designation,
                "office_address": item.office_address,
                "district": item.district,
                "state": item.state,
                "jurisdiction": item.jurisdiction,
                "reason": item.reason,
                "document_url": document_url,
                "status": item.status,
                "created_at": item.created_at,
            })
        return Response(results)


class AdminVerificationDecisionView(APIView):
    authentication_classes = [ResolveNetJWTAuthentication]
    permission_classes = [IsResolveNetSuperAdmin]

    def post(self, request, request_id, decision):
        if decision not in ("approve", "reject"):
            raise ValidationError({"decision": "Decision must be approve or reject."})
        with transaction.atomic():
            application = get_object_or_404(
                GovernmentVerificationRequest.objects.select_for_update(of=("self",)).select_related("user", "department"),
                pk=request_id,
            )
            if application.status != GovernmentVerificationRequest.Status.PENDING:
                raise ValidationError({"detail": "This request has already been reviewed."})
            if application.user_id == request.user.id:
                raise PermissionDenied("A Super Admin cannot approve their own application.")
            if decision == "approve" and not application.supporting_document_path:
                raise ValidationError({"detail": "An application cannot be approved without its signed authorisation document."})

            application.reviewed_by = request.user
            application.reviewed_at = timezone.now()
            application.review_note = str(request.data.get("review_note", "")).strip()[:500]
            if decision == "approve":
                department = application.department or _department_for_approval(application)
                application.department = department
                profile, _ = Profile.objects.get_or_create(user=application.user)
                profile.role = Profile.Role.OFFICIAL
                profile.save(update_fields=["role", "updated_at"])
                DepartmentMembership.objects.update_or_create(
                    user=application.user,
                    department=department,
                    defaults={"designation": application.designation, "is_active": True},
                )
                application.status = GovernmentVerificationRequest.Status.APPROVED
            else:
                application.status = GovernmentVerificationRequest.Status.REJECTED
            application.save(update_fields=["department", "status", "reviewed_by", "reviewed_at", "review_note"])
            _audit(request, f"government.application_{decision}d", application, {"department_name": application.department_name})

        return Response({"status": application.status, "review_note": application.review_note})
