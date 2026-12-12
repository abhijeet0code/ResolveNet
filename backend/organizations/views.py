import re
import uuid
from urllib.parse import urlparse

from django.conf import settings
from django.core.validators import validate_email
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle
from rest_framework.views import APIView

from feedback_main.supabase_storage import supabase
from government.permissions import IsResolveNetSuperAdmin, has_configured_superadmin
from government.models import GovernmentAuditLog
from .models import Organization, OrganizationMembership, OrganizationVerificationRequest


PRIVATE_BUCKET = "verification-documents"
MAX_FILE_BYTES = 5 * 1024 * 1024
ALLOWED_TYPES = {
    "application/pdf": (".pdf", b"%PDF-"),
    "image/jpeg": (".jpg", bytes([255, 216, 255])),
    "image/png": (".png", bytes([137, 80, 78, 71, 13, 10, 26, 10]),
    ),
}
ORG_TYPES = {choice for choice, _ in Organization.Type.choices}


class OrganizationApplicationThrottle(ScopedRateThrottle):
    scope = "organization_application"


class OrganizationApplicationIPThrottle(SimpleRateThrottle):
    scope = "organization_application_ip"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


def _audit(request, action, target, metadata=None):
    GovernmentAuditLog.objects.create(
        actor=request.user,
        action=action,
        target_type=target.__class__.__name__,
        target_id=str(target.pk),
        metadata=metadata or {},
        ip_address=request.META.get("REMOTE_ADDR"),
    )


def _store_private_file(upload, user_id, label):
    if upload is None:
        raise ValidationError({label: "This supporting document is required."})
    if upload.size <= 0 or upload.size > MAX_FILE_BYTES:
        raise ValidationError({label: "Upload a file between 1 byte and 5 MB."})
    file_type = upload.content_type
    if file_type not in ALLOWED_TYPES:
        raise ValidationError({label: "Only PDF, JPG and PNG files are accepted."})
    upload.seek(0)
    signature = upload.read(8)
    if not signature.startswith(ALLOWED_TYPES[file_type][1]):
        raise ValidationError({label: "The file contents do not match the declared file type."})
    upload.seek(0)
    path = f"organization-applications/{user_id}/{uuid.uuid4().hex}{ALLOWED_TYPES[file_type][0]}"
    supabase.storage.from_(PRIVATE_BUCKET).upload(
        path=path,
        file=upload.read(),
        file_options={"content-type": file_type, "upsert": "false"},
    )
    return path


def _validate_application(data):
    errors = {}
    organization_type = str(data.get("organization_type", "")).strip().lower()
    if organization_type not in ORG_TYPES:
        errors["organization_type"] = "Choose government, college, university or industry."

    fields = {
        "legal_name": (200, 3), "display_name": (200, 2),
        "representative_name": (120, 3), "representative_designation": (150, 2),
        "address": (300, 10), "city": (100, 2), "state": (100, 2),
        "country": (100, 2), "contact_phone": (20, 7),
    }
    cleaned = {}
    for field, (limit, minimum) in fields.items():
        value = str(data.get(field, "")).strip()
        if len(value) < minimum or len(value) > limit:
            errors[field] = f"Enter between {minimum} and {limit} characters."
        cleaned[field] = value

    official_email = str(data.get("official_email", "")).strip().lower()
    try:
        validate_email(official_email)
    except DjangoValidationError:
        errors["official_email"] = "Enter a valid organization contact email."
    if len(official_email) > 254:
        errors["official_email"] = "Email address is too long."
    cleaned["official_email"] = official_email

    phone = cleaned.get("contact_phone", "")
    if phone and not re.fullmatch(r"\+?[0-9][0-9\s()-]{5,18}[0-9]", phone):
        errors["contact_phone"] = "Enter a valid phone number."

    website = str(data.get("official_website", "")).strip()
    if website:
        parsed = urlparse(website)
        if parsed.scheme != "https" or not parsed.hostname:
            errors["official_website"] = "Use a valid HTTPS organization website."
    cleaned["official_website"] = website

    registration = str(data.get("registration_number", "")).strip()
    if len(registration) > 100:
        errors["registration_number"] = "Registration number is too long."
    cleaned["registration_number"] = registration

    verification_data = data.get("verification_data", {})
    if isinstance(verification_data, str):
        import json
        try:
            verification_data = json.loads(verification_data)
        except (TypeError, ValueError):
            verification_data = None
    if not isinstance(verification_data, dict):
        errors["verification_data"] = "Provide valid structured verification details."
        verification_data = {}

    required_evidence = {
        "government": ("government_order_number", "department_parent"),
        "college": ("affiliating_university", "affiliation_number"),
        "university": ("recognition_authority", "recognition_reference"),
        "industry": ("business_identifier_type", "business_identifier"),
    }
    if organization_type == "industry" and verification_data.get("business_identifier_type") not in {"CIN", "LLPIN", "GSTIN", "OTHER_REGISTERED_ID"}:
        errors["verification_data.business_identifier_type"] = "Choose CIN, LLPIN, GSTIN or another registered identifier."
    if organization_type in required_evidence:
        for key in required_evidence[organization_type]:
            value = str(verification_data.get(key, "")).strip()
            if not value or len(value) > 180:
                errors[f"verification_data.{key}"] = "This verification detail is required (maximum 180 characters)."
            else:
                verification_data[key] = value
    if len(verification_data) > 20 or any(len(str(k)) > 60 or len(str(v)) > 500 for k, v in verification_data.items()):
        errors["verification_data"] = "Verification details exceed the allowed limits."
    cleaned["verification_data"] = verification_data
    cleaned["organization_type"] = organization_type
    return cleaned, errors


class OrganizationApplicationSubmitView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [OrganizationApplicationThrottle, OrganizationApplicationIPThrottle]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        if not request.user.is_active or request.user.is_superuser:
            raise PermissionDenied("This account cannot submit an organization verification request.")
        if not has_configured_superadmin():
            return Response(
                {"detail": "Organization verification is unavailable because no designated active ResolveNet Super Admin is configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if OrganizationMembership.objects.filter(user=request.user, is_active=True).exists():
            raise ValidationError({"detail": "This account already represents an active verified organization."})
        if OrganizationVerificationRequest.objects.filter(applicant=request.user, status="pending").exists():
            raise ValidationError({"detail": "You already have a pending organization verification request."})

        cleaned, errors = _validate_application(request.data)
        if errors:
            raise ValidationError(errors)

        registration_path = _store_private_file(request.FILES.get("registration_document"), request.user.pk, "registration_document")
        try:
            authority_path = _store_private_file(request.FILES.get("authority_document"), request.user.pk, "authority_document")
        except Exception:
            try:
                supabase.storage.from_(PRIVATE_BUCKET).remove([registration_path])
            except Exception:
                pass
            raise

        try:
            with transaction.atomic():
                application = OrganizationVerificationRequest.objects.create(
                    applicant=request.user,
                    supporting_document_path=registration_path,
                    authority_document_path=authority_path,
                    **cleaned,
                )
                _audit(request, "organization.application_submitted", application, {
                    "organization_type": application.organization_type,
                    "display_name": application.display_name,
                })
        except IntegrityError as exc:
            for path in (registration_path, authority_path):
                try:
                    supabase.storage.from_(PRIVATE_BUCKET).remove([path])
                except Exception:
                    pass
            if OrganizationVerificationRequest.objects.filter(applicant=request.user, status="pending").exists():
                raise ValidationError({"detail": "You already have a pending organization verification request."}) from exc
            raise
        return Response({"id": str(application.pk), "status": application.status}, status=status.HTTP_201_CREATED)


class MyOrganizationApplicationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        item = request.user.organization_verification_requests.order_by("-created_at").first()
        if item is None:
            return Response({"status": "not_submitted"})
        return Response({"id": str(item.pk), "status": item.status, "created_at": item.created_at,
                         "reviewed_at": item.reviewed_at, "review_note": item.review_note})


class AdminOrganizationVerificationQueueView(APIView):
    permission_classes = [IsResolveNetSuperAdmin]

    def get(self, request):
        state = request.query_params.get("status", "pending")
        qs = OrganizationVerificationRequest.objects.select_related("applicant").order_by("created_at")
        if state not in OrganizationVerificationRequest.Status.values:
            raise ValidationError({"status": "Choose pending, approved, rejected or withdrawn."})
        qs = qs.filter(status=state)
        results = []
        for item in qs:
            documents = {}
            for label, path in (("registration_document", item.supporting_document_path),
                                ("authority_document", item.authority_document_path)):
                try:
                    signed = supabase.storage.from_(PRIVATE_BUCKET).create_signed_url(path, 300)
                    url = signed.get("signedURL") or signed.get("signedUrl")
                    if url and url.startswith("/"):
                        url = f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1{url}"
                    documents[label] = url
                except Exception:
                    documents[label] = None
            results.append({
                "id": str(item.pk), "applicant_id": item.applicant_id,
                "applicant_email": item.applicant.email,
                "organization_type": item.organization_type, "legal_name": item.legal_name,
                "display_name": item.display_name, "registration_number": item.registration_number,
                "official_website": item.official_website, "official_email": item.official_email,
                "contact_phone": item.contact_phone, "representative_name": item.representative_name,
                "representative_designation": item.representative_designation, "address": item.address,
                "city": item.city, "state": item.state, "country": item.country,
                "verification_data": item.verification_data, "documents": documents,
                "status": item.status, "created_at": item.created_at,
            })
        return Response(results)


class AdminOrganizationVerificationDecisionView(APIView):
    permission_classes = [IsResolveNetSuperAdmin]

    def post(self, request, request_id, decision):
        if decision not in ("approve", "reject"):
            raise ValidationError({"decision": "Decision must be approve or reject."})
        with transaction.atomic():
            item = get_object_or_404(
                OrganizationVerificationRequest.objects.select_for_update().select_related("applicant"),
                pk=request_id,
            )
            if item.status != OrganizationVerificationRequest.Status.PENDING:
                raise ValidationError({"detail": "This request has already been reviewed."})
            if item.applicant_id == request.user.id:
                raise PermissionDenied("A Super Admin cannot approve their own application.")
            item.reviewed_by = request.user
            item.reviewed_at = timezone.now()
            item.review_note = str(request.data.get("review_note", "")).strip()[:500]
            if decision == "approve":
                parsed = urlparse(item.official_website) if item.official_website else None
                domain = (parsed.hostname or "").lower().removeprefix("www.") if parsed else ""
                organization = Organization.objects.create(
                    organization_type=item.organization_type, is_verified=True, legal_name=item.legal_name,
                    display_name=item.display_name, registration_number=item.registration_number,
                    official_website=item.official_website, official_email_domain=domain,
                    address=item.address, city=item.city, state=item.state, country=item.country,
                    verification_reference=item.registration_number or str(item.pk),
                    verified_at=timezone.now(),
                )
                OrganizationMembership.objects.create(
                    organization=organization, user=item.applicant,
                    designation=item.representative_designation, is_primary_contact=True,
                )
                item.status = OrganizationVerificationRequest.Status.APPROVED
            else:
                item.status = OrganizationVerificationRequest.Status.REJECTED
            item.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note"])
            _audit(request, f"organization.application_{decision}d", item, {
                "organization_type": item.organization_type, "display_name": item.display_name,
            })
        return Response({"status": item.status, "review_note": item.review_note})


class VerifiedOrganizationListView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        items = Organization.objects.filter(is_verified=True, is_active=True).values(
            "id", "organization_type", "display_name", "official_website", "city", "state", "country"
        )
        return Response(list(items))
