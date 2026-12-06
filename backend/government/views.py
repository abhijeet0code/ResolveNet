from django.db import IntegrityError, transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.jwt_authentication import ResolveNetJWTAuthentication
from posts.models import Post, Suggestion

from .models import (
    Department, DepartmentMembership,
    PostDepartmentAssignment, ComplaintStatusHistory, GovernmentCollaboration,
    OfficialResponse, DepartmentFollow, OfficialFollow, GovernmentAuditLog,
)
from .permissions import IsResolveNetSuperAdmin, IsVerifiedGovernmentOfficial
from .serializers import (
    DepartmentSerializer,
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
        counts["departments"] = list(Department.objects.filter(id__in=department_ids).values("id", "name", "slug", "jurisdiction"))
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

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsVerifiedGovernmentOfficial()]
        return [permissions.IsAuthenticated()]

    def get(self, request):
        qs = GovernmentCollaboration.objects.filter(
            status__in=[GovernmentCollaboration.Status.ACCEPTED, GovernmentCollaboration.Status.PLANNING,
                        GovernmentCollaboration.Status.IMPLEMENTATION, GovernmentCollaboration.Status.COMPLETED],
            department__is_active=True,
            post__status=Post.Status.PUBLISHED,
        ).select_related("department", "post", "suggestion")
        post_id = request.query_params.get("post")
        suggestion_id = request.query_params.get("suggestion")
        if not post_id and not suggestion_id:
            raise ValidationError({"detail": "Filter collaborations by a post or suggestion ID."})
        if post_id:
            qs = qs.filter(post_id=post_id)
        if suggestion_id:
            qs = qs.filter(suggestion_id=suggestion_id, suggestion__parent__isnull=True)
        return Response(CollaborationSerializer(qs, many=True).data)

    def post(self, request):
        serializer = CollaborationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        post = serializer.validated_data["post"]
        if post.status != Post.Status.PUBLISHED:
            raise PermissionDenied("Only published complaints can receive government collaboration.")
        department = serializer.validated_data["department"]
        if not request.user.government_memberships.filter(
            department=department, department__is_active=True, is_active=True
        ).exists():
            raise PermissionDenied("You are not a member of the selected department.")
        suggestion = serializer.validated_data.get("suggestion")
        if suggestion and (suggestion.parent_id is not None or suggestion.post_id != serializer.validated_data["post"].id):
            raise ValidationError({"suggestion": "Collaboration is available only on a top-level suggestion belonging to this complaint."})
        if not PostDepartmentAssignment.objects.filter(
            post=serializer.validated_data["post"], department=department, department__is_active=True
        ).exists():
            raise PermissionDenied("The selected department must be assigned to this complaint before collaborating.")
        duplicate = GovernmentCollaboration.objects.filter(
            department=department, post=serializer.validated_data["post"], suggestion=suggestion
        ).exists()
        if duplicate:
            raise ValidationError({"detail": "This department has already recorded its collaboration on this item."})
        try:
            with transaction.atomic():
                collaboration = serializer.save(created_by=request.user, status=GovernmentCollaboration.Status.ACCEPTED)
        except IntegrityError:
            raise ValidationError({"detail": "This department has already recorded its collaboration on this item."})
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
