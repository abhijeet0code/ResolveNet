from django.urls import path

from .views import (
    OrganizationApplicationSubmitView,
    MyOrganizationApplicationView,
    AdminOrganizationVerificationQueueView,
    AdminOrganizationVerificationDecisionView,
    VerifiedOrganizationListView,
)

urlpatterns = [
    path("apply/", OrganizationApplicationSubmitView.as_view(), name="organization-apply"),
    path("my-application/", MyOrganizationApplicationView.as_view(), name="organization-my-application"),
    path("admin/verification-requests/", AdminOrganizationVerificationQueueView.as_view(), name="organization-verification-queue"),
    path("admin/verification-requests/<uuid:request_id>/<str:decision>/", AdminOrganizationVerificationDecisionView.as_view(), name="organization-verification-decision"),
    path("verified/", VerifiedOrganizationListView.as_view(), name="verified-organizations"),
]
