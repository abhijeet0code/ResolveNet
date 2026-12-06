from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.jwt_authentication import ResolveNetJWTAuthentication
from accounts.models import Profile
from posts.models import Post, Suggestion

from .models import (
    Department, GovernmentVerificationRequest, DepartmentMembership,
    PostDepartmentAssignment, ComplaintStatusHistory, GovernmentCollaboration,
    OfficialResponse, DepartmentFollow, OfficialFollow, GovernmentAuditLog,
)
from .permissions import IsResolveNetSuperAdmin, IsVerifiedGovernmentOfficial
from .serializers import (
    DepartmentSerializer, VerificationRequestSerializer, AdminVerificationSerializer,
    AssignmentSerializer, StatusUpdateSerializer, OfficialResponseSerializer,
    CollaborationSerializer,
)


# Government endpoints deliberately accept only verified Supabase Bearer JWTs.
# The shared authenticator accepts only signed ResolveNet or Supabase Bearer JWTs.
JWT_AUTH = [ResolveNetJWTAuthentication]


def audit(request, action, target, metadata=None):
    GovernmentAuditLog.objects.create(
        actor=request.user if request.user.is_authenticated else None,
        action=action,
        target_type=target.__class__.__name__,
        target_id=str(target.pk),
        metadata=metadata or {},
        ip_address=request.META.get("REMOTE_ADDR"),
    )


class DepartmentListView(APIView):
    authentication_classes = JWT_AUTH
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        departments = Department.objects.filter(
            is_active=True,
            memberships__is_active=True,
            memberships__user__is_active=True,
        ).annotate(
            complaint_count=Count("complaint_assignments", distinct=True)
        )
        return Response(DepartmentSerializer(departments, many=True).data)


class GovernmentApplicationView(APIView):
    authentication_classes = JWT_AUTH
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = VerificationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        department = get_object_or_404(Department, pk=serializer.validated_data["department"].pk, is_active=True)
        if not request.user.is_active or request.user.is_superuser:
            raise PermissionDenied("This account cannot submit a government application.")
        if DepartmentMembership.objects.filter(user=request.user, is_active=True).exists():
            raise ValidationError({"detail": "This account already has an active government membership."})
        application, created = GovernmentVerificationRequest.objects.get_or_create(
            user=request.user, status=GovernmentVerificationRequest.Status.PENDING,
            defaults={**serializer.validated_data, "department": department},
        )
        if not created:
            raise ValidationError({"detail": "You already have a pending verification request."})
        # Email is a notification only; the database request remains the source of truth.
        if settings.GOVERNMENT_ADMIN_EMAIL:
            send_mail(
                "ResolveNet: government verification request",
                f"A government verification request was submitted by {request.user.email}. Department: {department.name}.",
                settings.DEFAULT_FROM_EMAIL,
                [settings.GOVERNMENT_ADMIN_EMAIL],
                fail_silently=True,
            )
        audit(request, "government.application_submitted", application)
        return Response(VerificationRequestSerializer(application).data, status=status.HTTP_201_CREATED)


class AdminVerificationListView(APIView):
    authentication_classes = JWT_AUTH
    permission_classes = [IsResolveNetSuperAdmin]

    def get(self, request):
        qs = GovernmentVerificationRequest.objects.select_related("user", "department").order_by("created_at")
        state = request.query_params.get("status", "pending")
        if state in GovernmentVerificationRequest.Status.values:
            qs = qs.filter(status=state)
        return Response([{
            "id": item.id, "user_id": item.user_id, "email": item.user.email,
            "department": item.department.name, "department_id": item.department_id,
            "official_email": item.official_email, "designation": item.designation,
            "jurisdiction": item.jurisdiction, "reason": item.reason,
            "status": item.status, "created_at": item.created_at,
        } for item in qs])


class AdminVerificationDecisionView(APIView):
    authentication_classes = JWT_AUTH
    permission_classes = [IsResolveNetSuperAdmin]

    def post(self, request, request_id, decision):
        if decision not in ("approve", "reject"):
            raise ValidationError({"decision": "Decision must be approve or reject."})
        serializer = AdminVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            application = get_object_or_404(
                GovernmentVerificationRequest.objects.select_for_update(of=("self",)).select_related("user", "department"),
                pk=request_id,
            )
            if application.status != GovernmentVerificationRequest.Status.PENDING:
                raise ValidationError({"detail": "This request has already been reviewed."})
            if application.user_id == request.user.id:
                raise PermissionDenied("A Super Admin cannot approve their own application.")
            application.reviewed_by = request.user
            application.reviewed_at = timezone.now()
            application.review_note = serializer.validated_data.get("review_note", "")
            if decision == "approve":
                profile, _ = Profile.objects.get_or_create(user=application.user)
                profile.role = Profile.Role.OFFICIAL
                profile.save(update_fields=["role", "updated_at"])
                DepartmentMembership.objects.update_or_create(
                    user=application.user, department=application.department,
                    defaults={"designation": application.designation, "is_active": True},
                )
                application.status = GovernmentVerificationRequest.Status.APPROVED
            else:
                application.status = GovernmentVerificationRequest.Status.REJECTED
            application.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note"])
            action_name = "government.application_approved" if decision == "approve" else "government.application_rejected"
            audit(request, action_name, application, {"department_id": application.department_id})
        return Response({"status": application.status, "review_note": application.review_note})


class DepartmentComplaintAssignmentView(APIView):
    authentication_classes = JWT_AUTH
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, post_id):
        post = get_object_or_404(Post, pk=post_id)
        if post.author_id != request.user.id and not IsResolveNetSuperAdmin().has_permission(request, self):
            raise PermissionDenied("Only the complaint author or designated Super Admin can assign its primary department.")
        department = get_object_or_404(
            Department.objects.filter(
                is_active=True,
                memberships__is_active=True,
                memberships__user__is_active=True,
            ).distinct(),
            pk=request.data.get("department"),
        )
        assignment, created = PostDepartmentAssignment.objects.get_or_create(
            post=post, department=department, defaults={"assigned_by": request.user},
        )
        if not created:
            raise ValidationError({"detail": "This complaint is already assigned to that department."})
        audit(request, "complaint.department_assigned", assignment)
        return Response(AssignmentSerializer(assignment).data, status=status.HTTP_201_CREATED)


class GovernmentInboxView(APIView):
    authentication_classes = JWT_AUTH
    permission_classes = [IsVerifiedGovernmentOfficial]

    def get(self, request):
        memberships = request.user.government_memberships.filter(is_active=True, department__is_active=True)
        department_ids = memberships.values_list("department_id", flat=True)
        qs = PostDepartmentAssignment.objects.filter(department_id__in=department_ids).select_related("post", "department").order_by("-created_at")
        return Response(AssignmentSerializer(qs, many=True).data)


class GovernmentDashboardView(APIView):
    authentication_classes = JWT_AUTH
    permission_classes = [IsVerifiedGovernmentOfficial]

    def get(self, request):
        department_ids = request.user.government_memberships.filter(is_active=True, department__is_active=True).values_list("department_id", flat=True)
        qs = PostDepartmentAssignment.objects.filter(department_id__in=department_ids)
        counts = {value: qs.filter(status=value).count() for value, _label in PostDepartmentAssignment.Status.choices}
        counts["total"] = qs.count()
        counts["departments"] = list(Department.objects.filter(id__in=department_ids).values("id", "name", "slug"))
        return Response(counts)


class GovernmentStatusUpdateView(APIView):
    authentication_classes = JWT_AUTH
    permission_classes = [IsVerifiedGovernmentOfficial]

    def patch(self, request, assignment_id):
        serializer = StatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment = get_object_or_404(
            PostDepartmentAssignment.objects.filter(department__memberships__user=request.user, department__memberships__is_active=True,
                department__is_active=True,
            ).distinct(),
            pk=assignment_id,
            department__memberships__user=request.user,
            department__memberships__is_active=True,
        )
        old_status = assignment.status
        new_status = serializer.validated_data["status"]
        if old_status == new_status:
            return Response(AssignmentSerializer(assignment).data)
        assignment.status = new_status
        assignment.save(update_fields=["status", "updated_at"])
        ComplaintStatusHistory.objects.create(
            assignment=assignment, changed_by=request.user, previous_status=old_status,
            new_status=new_status, note=serializer.validated_data.get("note", ""),
        )
        audit(request, "complaint.status_changed", assignment, {"from": old_status, "to": new_status})
        return Response(AssignmentSerializer(assignment).data)


class OfficialResponseCreateView(APIView):
    authentication_classes = JWT_AUTH
    permission_classes = [IsVerifiedGovernmentOfficial]

    def post(self, request, assignment_id):
        assignment = get_object_or_404(
            PostDepartmentAssignment.objects.filter(department__memberships__user=request.user, department__memberships__is_active=True,
                department__is_active=True,
            ),
            pk=assignment_id,
        )
        body = str(request.data.get("body", "")).strip()
        if not body or len(body) > 3000:
            raise ValidationError({"body": "A response of 1–3000 characters is required."})
        response = OfficialResponse.objects.create(assignment=assignment, author=request.user, body=body, is_pinned=True)
        audit(request, "complaint.official_response_created", response)
        return Response(OfficialResponseSerializer(response).data, status=status.HTTP_201_CREATED)


class CollaborationCreateView(APIView):
    authentication_classes = JWT_AUTH
    permission_classes = [IsVerifiedGovernmentOfficial]

    def post(self, request):
        serializer = CollaborationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        department = serializer.validated_data["department"]
        if not request.user.government_memberships.filter(
            department=department, department__is_active=True, is_active=True
        ).exists():
            raise PermissionDenied("You are not a member of the selected department.")
        if not PostDepartmentAssignment.objects.filter(
            post=serializer.validated_data["post"], department=department, department__is_active=True
        ).exists():
            raise PermissionDenied("The selected department must be assigned to this complaint before collaborating.")
        collaboration = serializer.save(created_by=request.user)
        audit(request, "collaboration.created", collaboration)
        return Response(CollaborationSerializer(collaboration).data, status=status.HTTP_201_CREATED)


class FollowDepartmentView(APIView):
    authentication_classes = JWT_AUTH
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, department_id):
        department = get_object_or_404(
            Department.objects.filter(
                pk=department_id,
                is_active=True,
                memberships__is_active=True,
                memberships__user__is_active=True,
            ).distinct()
        )
        follow, created = DepartmentFollow.objects.get_or_create(department=department, user=request.user)
        if not created:
            follow.delete()
        return Response({"following": created})


class FollowOfficialView(APIView):
    authentication_classes = JWT_AUTH
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, official_id):
        from django.contrib.auth import get_user_model
        User = get_user_model()
        official = get_object_or_404(
            User.objects.filter(
                is_active=True,
                government_memberships__is_active=True,
                government_memberships__department__is_active=True,
            ).distinct(),
            pk=official_id,
        )
        if official.pk == request.user.pk:
            raise ValidationError({"detail": "You cannot follow yourself."})
        follow, created = OfficialFollow.objects.get_or_create(official=official, follower=request.user)
        if not created:
            follow.delete()
        return Response({"following": created})
