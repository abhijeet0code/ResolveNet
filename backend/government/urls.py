from django.urls import path

from .application_views import (
    VerifiedDepartmentListView,
    GovernmentApplicationSubmitView,
    AdminVerificationQueueView,
    AdminVerificationDecisionView,
    GovernmentMyApplicationStatusView,
)
from .views import (
    DepartmentComplaintAssignmentView,
    GovernmentInboxView,
    GovernmentDashboardView,
    GovernmentStatusUpdateView,
    OfficialResponseCreateView,
    CollaborationCreateView,
    FollowDepartmentView,
    FollowOfficialView,
)

urlpatterns = [
    path("departments/", VerifiedDepartmentListView.as_view(), name="government-departments"),
    path("apply/", GovernmentApplicationSubmitView.as_view(), name="government-apply"),
    path("my-application/", GovernmentMyApplicationStatusView.as_view(), name="government-my-application"),
    path("admin/verification-requests/", AdminVerificationQueueView.as_view(), name="government-verification-requests"),
    path("admin/verification-requests/<int:request_id>/<str:decision>/", AdminVerificationDecisionView.as_view(), name="government-verification-decision"),
    path("posts/<uuid:post_id>/assign-department/", DepartmentComplaintAssignmentView.as_view(), name="complaint-assign-department"),
    path("inbox/", GovernmentInboxView.as_view(), name="government-inbox"),
    path("dashboard/", GovernmentDashboardView.as_view(), name="government-dashboard"),
    path("assignments/<int:assignment_id>/status/", GovernmentStatusUpdateView.as_view(), name="government-status-update"),
    path("assignments/<int:assignment_id>/responses/", OfficialResponseCreateView.as_view(), name="government-official-response"),
    path("collaborations/", CollaborationCreateView.as_view(), name="government-collaboration-list-create"),
    path("departments/<int:department_id>/follow/", FollowDepartmentView.as_view(), name="department-follow"),
    path("officials/<int:official_id>/follow/", FollowOfficialView.as_view(), name="official-follow"),
]
