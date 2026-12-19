import re
import uuid
from urllib.parse import urlparse

from django.conf import settings
from django.core.validators import validate_email
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone, dateparse
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle
from rest_framework.views import APIView

from feedback_main.supabase_storage import supabase
from government.permissions import IsResolveNetSuperAdmin, has_configured_superadmin
from government.models import GovernmentAuditLog
from accounts.models import Profile
from .models import Organization, OrganizationMembership, OrganizationVerificationRequest


PRIVATE_BUCKET = "verification-documents"
MAX_FILE_BYTES = 5 * 1024 * 1024
ALLOWED_TYPES = {
    "application/pdf": (".pdf", b"%PDF-"),
    "image/jpeg": (".jpg", bytes([255, 216, 255])),
    "image/png": (".png", bytes([137, 80, 78, 71, 13, 10, 26, 10]),
    ),
}
ORG_TYPES = {Organization.Type.COLLEGE, Organization.Type.UNIVERSITY, Organization.Type.INDUSTRY}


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
        errors["organization_type"] = "Government departments use the existing government verification workflow. Choose college, university or industry."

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
        profile = Profile.objects.filter(user=request.user).only("occupation").first()
        eligible_occupations = {
            Profile.Occupation.CITIZEN,
            Profile.Occupation.GOVERNMENT_OFFICIAL,
            Profile.Occupation.WORKING_PROFESSIONAL,
            Profile.Occupation.PRIVATE_SECTOR,
        }
        if not profile or profile.occupation not in eligible_occupations:
            raise PermissionDenied(
                "Organization verification is available to citizens, working professionals, "
                "government officials and private-sector employees."
            )
        if not has_configured_superadmin():
            return Response(
                {"detail": "Organization verification is unavailable because no designated active ResolveNet Super Admin is configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if OrganizationMembership.objects.filter(user=request.user, is_active=True).exists() or OrganizationVerificationRequest.objects.filter(
            applicant=request.user, status=OrganizationVerificationRequest.Status.APPROVED
        ).exists():
            raise ValidationError({"detail": "This account already represents a verified organization and cannot submit another application."})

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
                # Serialize submissions per applicant so parallel requests cannot exceed five attempts.
                request.user.__class__.objects.select_for_update().get(pk=request.user.pk)
                if OrganizationMembership.objects.filter(user=request.user, is_active=True).exists():
                    raise ValidationError({"detail": "This account already represents a verified organization."})
                attempts = OrganizationVerificationRequest.objects.filter(applicant=request.user).count()
                if attempts >= 5:
                    raise ValidationError({"detail": "You have used all five organization verification attempts."})
                application = OrganizationVerificationRequest.objects.create(
                    applicant=request.user,
                    supporting_document_path=registration_path,
                    authority_document_path=authority_path,
                    **cleaned,
                )
                attempt_number = attempts + 1
                _audit(request, "organization.application_submitted", application, {
                    "organization_type": application.organization_type,
                    "display_name": application.display_name,
                    "attempt": attempt_number,
                })
        except Exception:
            for path in (registration_path, authority_path):
                try:
                    supabase.storage.from_(PRIVATE_BUCKET).remove([path])
                except Exception:
                    pass
            raise

        from government.notifications import notify_verification_admins
        transaction.on_commit(lambda: notify_verification_admins(
            "New organization verification application",
            f"An organization verification application (attempt {attempt_number}/5) was submitted by "
            f"{application.representative_name} ({request.user.email}) for {application.display_name}. "
            f"Review request ID: {application.pk}. Sign in to the ResolveNet admin dashboard to review it."
        ))
        return Response({
            "id": str(application.pk),
            "status": application.status,
            "attempt_number": attempt_number,
            "attempts_remaining": 5 - attempt_number,
        }, status=status.HTTP_201_CREATED)


class MyOrganizationApplicationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        history = list(request.user.organization_verification_requests.order_by("-created_at").values(
            "id", "display_name", "organization_type", "status", "created_at", "reviewed_at", "review_note"
        ))
        latest = history[0] if history else None
        attempts = len(history)
        latest_application = request.user.organization_verification_requests.order_by("-created_at").first()
        latest_form = None
        if latest_application:
            latest_form = {
                "organization_type": latest_application.organization_type,
                "legal_name": latest_application.legal_name,
                "display_name": latest_application.display_name,
                "registration_number": latest_application.registration_number,
                "official_website": latest_application.official_website,
                "official_email": latest_application.official_email,
                "contact_phone": latest_application.contact_phone,
                "representative_name": latest_application.representative_name,
                "representative_designation": latest_application.representative_designation,
                "address": latest_application.address,
                "city": latest_application.city,
                "state": latest_application.state,
                "country": latest_application.country,
                "verification_data": latest_application.verification_data,
            }
        return Response({
            "id": str(latest["id"]) if latest else None,
            "status": latest["status"] if latest else "not_submitted",
            "created_at": latest["created_at"] if latest else None,
            "reviewed_at": latest["reviewed_at"] if latest else None,
            "review_note": latest["review_note"] if latest else "",
            "attempt_count": attempts,
            "attempts_remaining": max(0, 5 - attempts),
            "verified": OrganizationMembership.objects.filter(user=request.user, is_active=True).exists(),
            "history": history,
            "latest_application": latest_form,
        })


class AdminOrganizationVerificationQueueView(APIView):
    permission_classes = [IsResolveNetSuperAdmin]

    def get(self, request):
        state = request.query_params.get("status", "pending")
        qs = OrganizationVerificationRequest.objects.select_related("applicant").order_by("created_at")
        if state in OrganizationVerificationRequest.Status.values:
            qs = qs.filter(status=state)
        elif state != "all":
            raise ValidationError({"status": "Choose pending, approved, rejected, withdrawn or all."})
        results = []
        attempt_numbers = {}
        for item in qs:
            attempt_numbers[item.applicant_id] = attempt_numbers.get(item.applicant_id, 0) + 1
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
                "status": item.status, "attempt_number": attempt_numbers[item.applicant_id],
                "created_at": item.created_at, "reviewed_at": item.reviewed_at,
                "reviewed_by": item.reviewed_by.email if item.reviewed_by else None,
                "review_note": item.review_note,
            })
        return Response(results)


class AdminOrganizationVerificationDecisionView(APIView):
    permission_classes = [IsResolveNetSuperAdmin]

    def post(self, request, request_id, decision):
        if decision not in ("approve", "reject"):
            raise ValidationError({"decision": "Decision must be approve or reject."})
        with transaction.atomic():
            applicant_id = get_object_or_404(
                OrganizationVerificationRequest.objects.only("applicant_id"), pk=request_id
            ).applicant_id
            # Lock applicant first to serialize with new submissions and other approvals.
            request.user.__class__.objects.select_for_update().get(pk=applicant_id)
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
                organization = None
                if item.registration_number:
                    organization = Organization.objects.select_for_update().filter(
                        organization_type=item.organization_type,
                        registration_number__iexact=item.registration_number,
                    ).first()
                if organization is None:
                    organization = Organization.objects.select_for_update().filter(
                        organization_type=item.organization_type,
                        legal_name__iexact=item.legal_name,
                    ).first()
                if organization and organization.registration_number and item.registration_number and organization.registration_number.lower() != item.registration_number.lower():
                    raise ValidationError({"detail": "The organization name matches an existing record but its registration identifier differs. Escalate for manual review."})
                if organization is None:
                    organization = Organization.objects.create(
                        organization_type=item.organization_type, is_verified=True, legal_name=item.legal_name,
                        display_name=item.display_name, registration_number=item.registration_number,
                        official_website=item.official_website, official_email_domain=domain,
                        address=item.address, city=item.city, state=item.state, country=item.country,
                        verification_reference=item.registration_number or str(item.pk),
                        verified_at=timezone.now(),
                    )
                else:
                    organization.is_verified = True
                    organization.is_active = True
                    organization.verified_at = timezone.now()
                    organization.save(update_fields=["is_verified", "is_active", "verified_at"])
                OrganizationMembership.objects.update_or_create(
                    organization=organization, user=item.applicant,
                    defaults={"designation": item.representative_designation, "is_primary_contact": True, "is_active": True},
                )
                item.status = OrganizationVerificationRequest.Status.APPROVED
            else:
                item.status = OrganizationVerificationRequest.Status.REJECTED
            item.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note"])
            if decision == "approve":
                # Once one application is approved, close all other pending attempts for this identity.
                for other in OrganizationVerificationRequest.objects.select_for_update().filter(
                    applicant_id=item.applicant_id,
                    status=OrganizationVerificationRequest.Status.PENDING,
                ).exclude(pk=item.pk):
                    other.status = OrganizationVerificationRequest.Status.REJECTED
                    other.reviewed_by = request.user
                    other.reviewed_at = item.reviewed_at
                    other.review_note = f"Superseded by approved request {item.pk}."
                    other.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note"])
                    _audit(request, "organization.application_superseded", other, {"approved_request_id": str(item.pk)})
            _audit(request, f"organization.application_{decision}d", item, {
                "organization_type": item.organization_type, "display_name": item.display_name,
            })
        return Response({
            "id": str(item.pk),
            "status": item.status,
            "review_note": item.review_note,
            "reviewed_at": item.reviewed_at,
        })


class VerifiedOrganizationListView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        items = Organization.objects.filter(is_verified=True, is_active=True).values(
            "id", "organization_type", "display_name", "official_website", "city", "state", "country"
        )
        return Response(list(items))


from datetime import date
from decimal import Decimal, InvalidOperation
from django.core.validators import validate_email as validate_email_value
from django.db.models import Q
from .models import AnonymousFormResponse, OrganizationForm, OrganizationFormQuestion


CHOICE_TYPES = {
    OrganizationFormQuestion.Type.SINGLE_CHOICE,
    OrganizationFormQuestion.Type.MULTIPLE_CHOICE,
    OrganizationFormQuestion.Type.DROPDOWN,
}
QUESTION_TYPES = {choice for choice, _label in OrganizationFormQuestion.Type.choices}
MAX_QUESTIONS = 50


class AnonymousFormSubmissionThrottle(SimpleRateThrottle):
    scope = "organization_form_submission"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


def _organization_membership(user, organization_id):
    if not user or not user.is_authenticated or not user.is_active:
        return None
    return OrganizationMembership.objects.filter(
        organization_id=organization_id,
        user=user,
        is_active=True,
        organization__is_verified=True,
        organization__is_active=True,
    ).select_related("organization").first()


def _serialize_question(question):
    return {
        "id": str(question.id),
        "prompt": question.prompt,
        "help_text": question.help_text,
        "question_type": question.question_type,
        "options": question.options,
        "is_required": question.is_required,
        "position": question.position,
        "rating_min": question.rating_min,
        "rating_max": question.rating_max,
        "validation": question.validation,
        "show_if": question.show_if,
    }


def _validate_question_payload(raw, position):
    if not isinstance(raw, dict):
        raise ValidationError({"questions": "Each question must be an object."})
    prompt = str(raw.get("prompt", "")).strip()
    question_type = str(raw.get("question_type", "")).strip()
    help_text = str(raw.get("help_text", "")).strip()
    if not prompt or len(prompt) > 300:
        raise ValidationError({"questions": "Question text is required and must be at most 300 characters."})
    if question_type not in QUESTION_TYPES:
        raise ValidationError({"questions": f"Unsupported question type: {question_type}."})
    if len(help_text) > 500:
        raise ValidationError({"questions": "Question description must be at most 500 characters."})

    options = raw.get("options", [])
    if question_type in CHOICE_TYPES or question_type == OrganizationFormQuestion.Type.BULLET_LIST:
        minimum = 2 if question_type in CHOICE_TYPES else 1
        if not isinstance(options, list) or not minimum <= len(options) <= 20:
            raise ValidationError({"questions": "Choice items require 2–20 options; bullet lists require 1–20 items."})
        options = [str(value).strip() for value in options]
        if any(not value or len(value) > 160 for value in options):
            raise ValidationError({"questions": "Options must be non-empty and at most 160 characters."})
        if question_type in CHOICE_TYPES and len(set(options)) != len(options):
            raise ValidationError({"questions": "Choice options must be unique."})
    else:
        options = []

    is_required = raw.get("is_required", False)
    if not isinstance(is_required, bool):
        raise ValidationError({"questions": "Required must be a boolean value."})
    rating_min = raw.get("rating_min", 1)
    rating_max = raw.get("rating_max", 5)
    if question_type == OrganizationFormQuestion.Type.RATING:
        if not isinstance(rating_min, int) or isinstance(rating_min, bool) or not isinstance(rating_max, int) or isinstance(rating_max, bool) or not 1 <= rating_min < rating_max <= 10:
            raise ValidationError({"questions": "Rating range must be within 1–10 and minimum must be below maximum."})

    validation = raw.get("validation", {})
    if not isinstance(validation, dict) or set(validation) - {"min_length", "max_length", "min_value", "max_value"}:
        raise ValidationError({"questions": "Only supported length and numeric validation rules may be configured."})
    cleaned_validation = {}
    for key in ("min_length", "max_length"):
        if key in validation:
            value = validation[key]
            if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 5000:
                raise ValidationError({"questions": f"{key} must be a whole number between 0 and 5000."})
            cleaned_validation[key] = value
    if cleaned_validation.get("min_length", 0) > cleaned_validation.get("max_length", 5000):
        raise ValidationError({"questions": "Minimum text length cannot exceed maximum text length."})
    for key in ("min_value", "max_value"):
        if key in validation:
            try:
                number = Decimal(str(validation[key]))
                if not number.is_finite() or abs(number) > Decimal("1000000000"):
                    raise InvalidOperation
                cleaned_validation[key] = str(number)
            except (InvalidOperation, ValueError):
                raise ValidationError({"questions": f"{key} must be a finite number within the supported range."})
    if Decimal(cleaned_validation.get("min_value", "-1000000000")) > Decimal(cleaned_validation.get("max_value", "1000000000")):
        raise ValidationError({"questions": "Minimum numeric value cannot exceed maximum numeric value."})
    if cleaned_validation and question_type not in (OrganizationFormQuestion.Type.SHORT_TEXT, OrganizationFormQuestion.Type.LONG_TEXT, OrganizationFormQuestion.Type.NAME, OrganizationFormQuestion.Type.NUMBER):
        raise ValidationError({"questions": "Length rules apply to text questions and numeric rules apply to number questions."})

    show_if = raw.get("show_if", {})
    if not isinstance(show_if, dict) or (show_if and set(show_if) != {"question_position", "operator", "value"}):
        raise ValidationError({"questions": "Conditional display must reference an earlier question with an operator and value."})
    if show_if:
        parent_position = show_if.get("question_position")
        operator = show_if.get("operator")
        if not isinstance(parent_position, int) or isinstance(parent_position, bool) or not 0 <= parent_position < position:
            raise ValidationError({"questions": "A conditional question must depend on an earlier question."})
        if operator not in {"equals", "not_equals", "contains", "not_empty"}:
            raise ValidationError({"questions": "Unsupported conditional operator."})
        if operator != "not_empty" and ("value" not in show_if or len(str(show_if["value"])) > 160):
            raise ValidationError({"questions": "Conditional values are required and limited to 160 characters."})
    if question_type in (OrganizationFormQuestion.Type.DESCRIPTION, OrganizationFormQuestion.Type.BULLET_LIST) and show_if:
        raise ValidationError({"questions": "Informational content blocks cannot have conditional display rules."})

    return {
        "prompt": prompt,
        "help_text": help_text,
        "question_type": question_type,
        "options": options,
        "is_required": is_required if question_type not in (OrganizationFormQuestion.Type.DESCRIPTION, OrganizationFormQuestion.Type.BULLET_LIST, OrganizationFormQuestion.Type.EMAIL, OrganizationFormQuestion.Type.NAME) else False,
        "position": position,
        "rating_min": rating_min,
        "rating_max": rating_max,
        "validation": cleaned_validation,
        "show_if": show_if,
    }


def _replace_questions(form, raw_questions):
    if not isinstance(raw_questions, list) or not 1 <= len(raw_questions) <= MAX_QUESTIONS:
        raise ValidationError({"questions": f"Add between 1 and {MAX_QUESTIONS} questions or content blocks."})
    validated = [_validate_question_payload(item, index) for index, item in enumerate(raw_questions)]
    for item in validated:
        condition = item.get("show_if") or {}
        if not condition:
            continue
        parent = validated[condition["question_position"]]
        if parent["question_type"] in (OrganizationFormQuestion.Type.DESCRIPTION, OrganizationFormQuestion.Type.BULLET_LIST):
            raise ValidationError({"questions": "Conditional display must depend on an answerable earlier question."})
        if condition["operator"] == "equals" and parent["question_type"] in CHOICE_TYPES and condition["value"] not in parent["options"]:
            raise ValidationError({"questions": "The conditional value must match an option on the earlier choice question."})
    if form.responses.exists():
        raise ValidationError({"questions": "Question structure is locked after the first response so existing anonymous answers cannot be detached from their questions. Edit form details or create a new version instead."})
    form.questions.all().delete()
    OrganizationFormQuestion.objects.bulk_create([
        OrganizationFormQuestion(form=form, **item) for item in validated
    ])


def _validate_answers(form, raw_answers):
    if not isinstance(raw_answers, dict):
        raise ValidationError({"answers": "Answers must be submitted as a question-ID object."})
    questions = list(form.questions.all())
    answerable = {
        str(question.id): question for question in questions
        if question.question_type not in (
            OrganizationFormQuestion.Type.DESCRIPTION,
            OrganizationFormQuestion.Type.BULLET_LIST,
        )
    }
    if set(raw_answers) - set(answerable):
        raise ValidationError({"answers": "The submission contains unknown or non-answerable question identifiers."})

    cleaned = {}
    answers_by_position = {}
    for question in questions:
        kind = question.question_type
        if kind in (OrganizationFormQuestion.Type.DESCRIPTION, OrganizationFormQuestion.Type.BULLET_LIST):
            continue
        condition = question.show_if or {}
        if condition:
            parent_value = answers_by_position.get(condition["question_position"])
            expected = condition.get("value")
            operator = condition["operator"]
            if operator == "not_empty":
                visible = parent_value not in (None, "", [])
            elif operator == "equals":
                visible = parent_value == expected
            elif operator == "not_equals":
                visible = parent_value != expected
            elif operator == "contains":
                visible = expected in parent_value if isinstance(parent_value, (str, list)) else False
            else:
                visible = False
            if not visible:
                if str(question.id) in raw_answers and raw_answers[str(question.id)] not in (None, "", []):
                    raise ValidationError({"answers": f'"{question.prompt}" is not applicable based on your earlier answer.'})
                answers_by_position[question.position] = None
                continue

        value = raw_answers.get(str(question.id))
        if value in (None, "", []):
            if question.is_required:
                raise ValidationError({"answers": f'"{question.prompt}" is required.'})
            answers_by_position[question.position] = None
            continue

        rules = question.validation or {}
        if kind in (OrganizationFormQuestion.Type.SHORT_TEXT, OrganizationFormQuestion.Type.LONG_TEXT, OrganizationFormQuestion.Type.NAME):
            maximum = min(rules.get("max_length", 200 if kind == OrganizationFormQuestion.Type.NAME else 1000 if kind == OrganizationFormQuestion.Type.SHORT_TEXT else 5000), 200 if kind == OrganizationFormQuestion.Type.NAME else 1000 if kind == OrganizationFormQuestion.Type.SHORT_TEXT else 5000)
            if not isinstance(value, str) or len(value.strip()) > maximum or len(value.strip()) < rules.get("min_length", 0):
                raise ValidationError({"answers": f'"{question.prompt}" does not meet the configured text length limits.'})
            value = value.strip()
            cleaned[str(question.id)] = value
        elif kind == OrganizationFormQuestion.Type.EMAIL:
            if not isinstance(value, str) or len(value) > 254:
                raise ValidationError({"answers": f'"{question.prompt}" must be a valid email address.'})
            try:
                validate_email_value(value)
            except DjangoValidationError:
                raise ValidationError({"answers": f'"{question.prompt}" must be a valid email address.'})
            value = value.strip().lower()
            cleaned[str(question.id)] = value
        elif kind in CHOICE_TYPES:
            if kind == OrganizationFormQuestion.Type.MULTIPLE_CHOICE:
                if not isinstance(value, list) or not value or len(value) > len(question.options) or any(item not in question.options for item in value):
                    raise ValidationError({"answers": f'"{question.prompt}" contains an invalid selection.'})
                value = list(dict.fromkeys(value))
            elif not isinstance(value, str) or value not in question.options:
                raise ValidationError({"answers": f'"{question.prompt}" contains an invalid selection.'})
            cleaned[str(question.id)] = value
        elif kind == OrganizationFormQuestion.Type.RATING:
            if not isinstance(value, int) or isinstance(value, bool) or not question.rating_min <= value <= question.rating_max:
                raise ValidationError({"answers": f'"{question.prompt}" must be a rating from {question.rating_min} to {question.rating_max}.'})
            cleaned[str(question.id)] = value
        elif kind == OrganizationFormQuestion.Type.NUMBER:
            try:
                number = Decimal(str(value))
                if not number.is_finite() or abs(number) > Decimal("1000000000"):
                    raise InvalidOperation
                if "min_value" in rules and number < Decimal(rules["min_value"]):
                    raise InvalidOperation
                if "max_value" in rules and number > Decimal(rules["max_value"]):
                    raise InvalidOperation
            except (InvalidOperation, ValueError):
                raise ValidationError({"answers": f'"{question.prompt}" is outside the configured numeric range.'})
            value = str(number)
            cleaned[str(question.id)] = value
        elif kind == OrganizationFormQuestion.Type.DATE:
            if not isinstance(value, str):
                raise ValidationError({"answers": f'"{question.prompt}" must be a valid date.'})
            try:
                date.fromisoformat(value)
            except ValueError:
                raise ValidationError({"answers": f'"{question.prompt}" must be a valid date.'})
            cleaned[str(question.id)] = value
        answers_by_position[question.position] = value
    return cleaned


class MyOrganizationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        memberships = OrganizationMembership.objects.filter(
            user=request.user, is_active=True, organization__is_verified=True, organization__is_active=True
        ).select_related("organization").order_by("-is_primary_contact", "organization__display_name")
        organizations = [{
            "id": str(item.organization_id),
            "display_name": item.organization.display_name,
            "organization_type": item.organization.organization_type,
            "designation": item.designation,
            "is_primary_contact": item.is_primary_contact,
        } for item in memberships]
        return Response({
            "organization": organizations[0] if organizations else None,
            "organizations": organizations,
        })



class OrganizationPublicProfileView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, user_id):
        memberships = OrganizationMembership.objects.filter(
            user_id=user_id,
            is_active=True,
            organization__is_verified=True,
            organization__is_active=True,
        ).select_related("organization").order_by("-is_primary_contact", "organization__display_name")
        return Response([{
            "id": str(item.organization_id),
            "organization_type": item.organization.organization_type,
            "display_name": item.organization.display_name,
            "designation": item.designation,
            "city": item.organization.city,
            "state": item.organization.state,
            "official_website": item.organization.official_website,
        } for item in memberships])


class OrganizationFormCollectionView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        organization_id = request.query_params.get("organization_id")
        forms = OrganizationForm.objects.filter(
            status=OrganizationForm.Status.PUBLISHED,
            allow_submissions=True,
            organization__is_verified=True,
            organization__is_active=True,
        ).filter(Q(closes_at__isnull=True) | Q(closes_at__gt=timezone.now())).select_related("organization").prefetch_related("questions")
        if organization_id:
            try:
                uuid.UUID(str(organization_id))
            except (TypeError, ValueError):
                raise ValidationError({"organization_id": "A valid organization identifier is required."})
            membership = _organization_membership(request.user, organization_id)
            if not membership:
                raise PermissionDenied("Only representatives of this organization can view its unpublished form drafts.")
            forms = OrganizationForm.objects.filter(
                organization_id=organization_id,
                organization__is_verified=True,
                organization__is_active=True,
            ).exclude(status=OrganizationForm.Status.ARCHIVED).select_related("organization").prefetch_related("questions")
        return Response([{
            "id": str(item.id), "title": item.title, "description": item.description,
            "department_label": item.department_label,
            "visibility": item.visibility, "organization_id": str(item.organization_id),
            "organization_name": item.organization.display_name,
            "organization_type": item.organization.organization_type,
            "questions": [_serialize_question(q) for q in item.questions.all()],
            "created_at": item.created_at,
            "closes_at": item.closes_at,
            "max_responses": item.max_responses,
            "response_count": item.responses.count() if organization_id else None,
        } for item in forms])

    def post(self, request):
        if not request.user.is_authenticated:
            raise PermissionDenied("Sign in with the organization representative account to create a form.")
        organization_id = request.data.get("organization_id")
        membership = _organization_membership(request.user, organization_id)
        if not membership:
            raise PermissionDenied("Only an active representative of a verified organization can create forms.")
        title = str(request.data.get("title", "")).strip()
        description = str(request.data.get("description", "")).strip()
        visibility = request.data.get("visibility", OrganizationForm.Visibility.PRIVATE)
        department_label = str(request.data.get("department_label", "")).strip()
        if not title or len(title) > 180 or len(description) > 2000:
            raise ValidationError({"title": "A title is required (maximum 180 characters); description is limited to 2,000 characters."})
        if len(department_label) > 160:
            raise ValidationError({"department_label": "Department or unit name is limited to 160 characters."})
        if visibility not in OrganizationForm.Visibility.values:
            raise ValidationError({"visibility": "Choose public or private analytics."})
        max_responses = request.data.get("max_responses")
        if max_responses in ("", None):
            max_responses = None
        else:
            try:
                max_responses = int(max_responses)
            except (TypeError, ValueError):
                raise ValidationError({"max_responses": "Enter a positive whole-number response limit."})
            if max_responses < 1 or max_responses > 1000000:
                raise ValidationError({"max_responses": "Response limit must be between 1 and 1,000,000."})
        retention_days = request.data.get("response_retention_days", 365)
        try:
            retention_days = int(retention_days)
        except (TypeError, ValueError):
            raise ValidationError({"response_retention_days": "Choose a retention period from 30 to 3650 days."})
        if not 30 <= retention_days <= 3650:
            raise ValidationError({"response_retention_days": "Choose a retention period from 30 to 3650 days."})
        confirmation_message = str(request.data.get("confirmation_message", "Thank you. Your response has been submitted.")).strip()
        if len(confirmation_message) > 500:
            raise ValidationError({"confirmation_message": "Confirmation message is limited to 500 characters."})
        closes_at_value = request.data.get("closes_at")
        closes_at = dateparse.parse_datetime(str(closes_at_value)) if closes_at_value else None
        if closes_at_value and not closes_at:
            raise ValidationError({"closes_at": "Enter a valid ISO date and time."})
        if closes_at and timezone.is_naive(closes_at):
            closes_at = timezone.make_aware(closes_at, timezone.get_current_timezone())
        if closes_at and closes_at <= timezone.now():
            raise ValidationError({"closes_at": "The closing date must be in the future."})
        with transaction.atomic():
            form = OrganizationForm.objects.create(
                organization=membership.organization, created_by=request.user,
                title=title, description=description, department_label=department_label, visibility=visibility,
                max_responses=max_responses, response_retention_days=retention_days,
                confirmation_message=confirmation_message, closes_at=closes_at,
            )
            _replace_questions(form, request.data.get("questions"))
            _audit(request, "organization.form_created", form, {"organization_id": str(membership.organization_id)})
        return Response({"id": str(form.id), "status": form.status}, status=status.HTTP_201_CREATED)


class OrganizationFormDetailView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, form_id):
        form = get_object_or_404(
            OrganizationForm.objects.select_related("organization").prefetch_related("questions"),
            pk=form_id,
            organization__is_verified=True,
            organization__is_active=True,
        )
        member = _organization_membership(request.user, form.organization_id)
        if form.status != OrganizationForm.Status.PUBLISHED and not member:
            raise PermissionDenied("This form is not publicly available.")
        data = {
            "id": str(form.id), "title": form.title, "description": form.description,
            "department_label": form.department_label,
            "visibility": form.visibility, "status": form.status,
            "organization_id": str(form.organization_id), "organization_name": form.organization.display_name,
            "questions": [_serialize_question(q) for q in form.questions.all()],
            "closes_at": form.closes_at,
            "confirmation_message": form.confirmation_message,
        }
        if member:
            data["max_responses"] = form.max_responses
            data["response_count"] = form.responses.count()
            data["response_retention_days"] = form.response_retention_days
        return Response(data)

    def patch(self, request, form_id):
        with transaction.atomic():
            form = get_object_or_404(OrganizationForm.objects.select_for_update(), pk=form_id)
            if not _organization_membership(request.user, form.organization_id):
                raise PermissionDenied("Only representatives of this organization can manage its forms.")
            if form.status in (OrganizationForm.Status.ARCHIVED, OrganizationForm.Status.CLOSED):
                raise ValidationError({"detail": "Closed or archived forms cannot be edited."})
            for field, limit in (("title", 180), ("description", 2000)):
                if field in request.data:
                    value = str(request.data[field]).strip()
                    if (field == "title" and not value) or len(value) > limit:
                        raise ValidationError({field: f"Enter a value of at most {limit} characters."})
                    setattr(form, field, value)
            if "department_label" in request.data:
                department_label = str(request.data["department_label"]).strip()
                if len(department_label) > 160:
                    raise ValidationError({"department_label": "Department or unit name is limited to 160 characters."})
                form.department_label = department_label
            if "visibility" in request.data:
                if request.data["visibility"] not in OrganizationForm.Visibility.values:
                    raise ValidationError({"visibility": "Choose public or private analytics."})
                form.visibility = request.data["visibility"]
            if "status" in request.data:
                if request.data["status"] not in (OrganizationForm.Status.DRAFT, OrganizationForm.Status.PUBLISHED, OrganizationForm.Status.CLOSED):
                    raise ValidationError({"status": "Choose draft, published or closed."})
                form.status = request.data["status"]
            if "questions" in request.data:
                _replace_questions(form, request.data["questions"])
            if "max_responses" in request.data:
                raw_limit = request.data["max_responses"]
                if raw_limit in ("", None):
                    form.max_responses = None
                else:
                    try:
                        form.max_responses = int(raw_limit)
                    except (TypeError, ValueError):
                        raise ValidationError({"max_responses": "Enter a positive whole-number response limit."})
                    if not 1 <= form.max_responses <= 1000000 or form.max_responses <= form.responses.count():
                        raise ValidationError({"max_responses": "The limit must be between 1 and 1,000,000 and must exceed the current response count."})
            if "confirmation_message" in request.data:
                message = str(request.data["confirmation_message"]).strip()
                if len(message) > 500:
                    raise ValidationError({"confirmation_message": "Confirmation message is limited to 500 characters."})
                form.confirmation_message = message
            if "response_retention_days" in request.data:
                try:
                    form.response_retention_days = int(request.data["response_retention_days"])
                except (TypeError, ValueError):
                    raise ValidationError({"response_retention_days": "Choose a retention period from 30 to 3650 days."})
                if not 30 <= form.response_retention_days <= 3650:
                    raise ValidationError({"response_retention_days": "Choose a retention period from 30 to 3650 days."})
            if "closes_at" in request.data:
                raw_close = request.data["closes_at"]
                closes_at = dateparse.parse_datetime(str(raw_close)) if raw_close else None
                if raw_close and not closes_at:
                    raise ValidationError({"closes_at": "Enter a valid ISO date and time."})
                if closes_at and timezone.is_naive(closes_at):
                    closes_at = timezone.make_aware(closes_at, timezone.get_current_timezone())
                if closes_at and closes_at <= timezone.now():
                    raise ValidationError({"closes_at": "The closing date must be in the future."})
                form.closes_at = closes_at
            if form.status == OrganizationForm.Status.PUBLISHED and form.closes_at and form.closes_at <= timezone.now():
                raise ValidationError({"closes_at": "A published form must have a future closing date or no closing date."})
            if form.status == OrganizationForm.Status.PUBLISHED and form.max_responses is not None and form.max_responses <= form.responses.count():
                raise ValidationError({"max_responses": "A published form's response limit must exceed its current response count."})
            form.save()
            _audit(request, "organization.form_updated", form, {"status": form.status, "visibility": form.visibility})
        return Response({"id": str(form.id), "status": form.status, "visibility": form.visibility})

    def delete(self, request, form_id):
        form = get_object_or_404(OrganizationForm, pk=form_id)
        if not _organization_membership(request.user, form.organization_id):
            raise PermissionDenied("Only representatives of this organization can archive its forms.")
        form.status = OrganizationForm.Status.ARCHIVED
        form.allow_submissions = False
        form.save(update_fields=["status", "allow_submissions", "updated_at"])
        _audit(request, "organization.form_archived", form)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AnonymousOrganizationFormSubmissionView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [AnonymousFormSubmissionThrottle]

    def post(self, request, form_id):
        with transaction.atomic():
            form = get_object_or_404(
                OrganizationForm.objects.select_for_update().prefetch_related("questions"),
                pk=form_id,
                status=OrganizationForm.Status.PUBLISHED,
                allow_submissions=True,
                organization__is_verified=True,
                organization__is_active=True,
            )
            if form.closes_at and form.closes_at <= timezone.now():
                raise ValidationError({"detail": "This form is no longer accepting responses."})
            if form.max_responses is not None and form.responses.count() >= form.max_responses:
                raise ValidationError({"detail": "This form has reached its response limit and is closed."})
            answers = _validate_answers(form, request.data.get("answers"))
            # Anonymous response rows deliberately contain no user/account ID,
            # respondent email, IP, user agent, cookie, or fingerprint.
            AnonymousFormResponse.objects.create(form=form, answers=answers)
            remaining = None if form.max_responses is None else max(form.max_responses - form.responses.count(), 0)
            if remaining == 0:
                form.allow_submissions = False
                form.status = OrganizationForm.Status.CLOSED
                form.save(update_fields=["allow_submissions", "status", "updated_at"])
        return Response({
            "submitted": True,
            "confirmation_message": form.confirmation_message,
            "remaining_responses": remaining,
        }, status=status.HTTP_201_CREATED)



class OrganizationFormAnalyticsView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, form_id):
        form = get_object_or_404(
            OrganizationForm.objects.select_related("organization").prefetch_related("questions"),
            pk=form_id,
            organization__is_verified=True,
            organization__is_active=True,
        )
        member = _organization_membership(request.user, form.organization_id)
        if form.status != OrganizationForm.Status.PUBLISHED and not member:
            raise PermissionDenied("This form is not available.")
        if form.visibility == OrganizationForm.Visibility.PRIVATE and not member:
            raise PermissionDenied("Analytics for this form are private to its organization.")
        total = form.responses.count()
        if not member and total < 10:
            return Response({"suppressed": True, "minimum_responses": 10, "response_count": total, "questions": []})
        results = []
        for question in form.questions.all():
            if question.question_type in (OrganizationFormQuestion.Type.DESCRIPTION, OrganizationFormQuestion.Type.BULLET_LIST):
                continue
            result = {"question_id": str(question.id), "prompt": question.prompt, "question_type": question.question_type}
            if question.question_type in CHOICE_TYPES:
                counts = {option: 0 for option in question.options}
                for answer in form.responses.values_list("answers", flat=True):
                    value = answer.get(str(question.id))
                    if isinstance(value, list):
                        for selected in value:
                            if selected in counts:
                                counts[selected] += 1
                    elif value in counts:
                        counts[value] += 1
                if not member and any(0 < count < 3 for count in counts.values()):
                    result["suppressed"] = True
                else:
                    result["counts"] = counts
            elif question.question_type == OrganizationFormQuestion.Type.RATING:
                values = [answer.get(str(question.id)) for answer in form.responses.values_list("answers", flat=True)]
                ratings = [value for value in values if isinstance(value, int)]
                rating_counts = {str(n): ratings.count(n) for n in range(question.rating_min, question.rating_max + 1)}
                if not member and any(0 < count < 3 for count in rating_counts.values()):
                    result["suppressed"] = True
                else:
                    result["average"] = round(sum(ratings) / len(ratings), 2) if ratings else None
                    result["counts"] = rating_counts
            else:
                answered_count = sum(1 for answer in form.responses.values_list("answers", flat=True) if str(question.id) in answer)
                if not member and 0 < answered_count < 3:
                    result["suppressed"] = True
                else:
                    result["answered_count"] = answered_count
                # Free-text values and email answers are never included in public analytics.
            results.append(result)
        return Response({"suppressed": False, "response_count": total, "visibility": form.visibility, "questions": results})


class OrganizationFormResponsesView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, form_id):
        form = get_object_or_404(OrganizationForm, pk=form_id)
        if not _organization_membership(request.user, form.organization_id):
            raise PermissionDenied("Only representatives of this organization can inspect anonymous responses.")
        responses = form.responses.all()[:500]
        return Response([{"answers": item.answers} for item in responses])
