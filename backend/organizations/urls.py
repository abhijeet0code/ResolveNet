from django.urls import path

from .views import (
    OrganizationApplicationSubmitView,
    MyOrganizationApplicationView,
    AdminOrganizationVerificationQueueView,
    AdminOrganizationVerificationDecisionView,
    VerifiedOrganizationListView,
    MyOrganizationView,
    OrganizationPublicProfileView,
    OrganizationFormCollectionView,
    OrganizationFormDetailView,
    AnonymousOrganizationFormSubmissionView,
    OrganizationFormAnalyticsView,
    OrganizationFormResponsesView,
)

urlpatterns = [
    path("apply/", OrganizationApplicationSubmitView.as_view(), name="organization-apply"),
    path("my-application/", MyOrganizationApplicationView.as_view(), name="organization-my-application"),
    path("admin/verification-requests/", AdminOrganizationVerificationQueueView.as_view(), name="organization-verification-queue"),
    path("admin/verification-requests/<uuid:request_id>/<str:decision>/", AdminOrganizationVerificationDecisionView.as_view(), name="organization-verification-decision"),
    path("verified/", VerifiedOrganizationListView.as_view(), name="verified-organizations"),
    path("mine/", MyOrganizationView.as_view(), name="my-organization"),
    path("profiles/<int:user_id>/", OrganizationPublicProfileView.as_view(), name="organization-public-profile"),
    path("forms/", OrganizationFormCollectionView.as_view(), name="organization-forms"),
    path("forms/<uuid:form_id>/", OrganizationFormDetailView.as_view(), name="organization-form-detail"),
    path("forms/<uuid:form_id>/submit/", AnonymousOrganizationFormSubmissionView.as_view(), name="organization-form-submit"),
    path("forms/<uuid:form_id>/analytics/", OrganizationFormAnalyticsView.as_view(), name="organization-form-analytics"),
    path("forms/<uuid:form_id>/responses/", OrganizationFormResponsesView.as_view(), name="organization-form-responses"),
]
