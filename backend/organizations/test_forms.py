from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIRequestFactory, force_authenticate

from .models import (
    AnonymousFormResponse, Organization, OrganizationForm,
    OrganizationFormQuestion, OrganizationMembership,
)
from .views import (
    AnonymousOrganizationFormSubmissionView,
    OrganizationFormAnalyticsView,
    OrganizationFormCollectionView,
    OrganizationFormResponsesView,
    OrganizationFormDetailView,
    OrganizationPublicProfileView,
    _validate_question_payload,
    _validate_answers,
)


class OrganizationFormsPrivacyTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.owner = User.objects.create_user(username="college@example.org", email="college@example.org", password="not-a-real-password")
        self.other = User.objects.create_user(username="student@example.org", email="student@example.org", password="not-a-real-password")
        self.organization = Organization.objects.create(
            organization_type=Organization.Type.COLLEGE,
            legal_name="Example College Trust",
            display_name="Example College",
            address="12 College Road",
            city="Gorakhpur",
            state="Uttar Pradesh",
            verified_at=timezone.now(),
            is_verified=True,
        )
        OrganizationMembership.objects.create(
            organization=self.organization, user=self.owner,
            designation="Principal", is_primary_contact=True,
        )
        self.form = OrganizationForm.objects.create(
            organization=self.organization, created_by=self.owner,
            title="Campus experience", visibility=OrganizationForm.Visibility.PRIVATE,
            status=OrganizationForm.Status.PUBLISHED,
        )
        self.question = OrganizationFormQuestion.objects.create(
            form=self.form, prompt="How would you rate the library?",
            question_type=OrganizationFormQuestion.Type.RATING,
            is_required=True, position=0, rating_min=1, rating_max=5,
        )

    def test_only_verified_organization_member_can_create_forms(self):
        request = self.factory.post("/api/organizations/forms/", {
            "organization_id": str(self.organization.id),
            "title": "New feedback form",
            "questions": [{"prompt": "Describe the issue", "question_type": "long_text"}],
        }, format="json")
        force_authenticate(request, user=self.other)
        response = OrganizationFormCollectionView.as_view()(request)
        self.assertEqual(response.status_code, 403)

    def test_anonymous_submission_stores_answers_without_respondent_identity(self):
        request = self.factory.post(
            f"/api/organizations/forms/{self.form.id}/submit/",
            {"answers": {str(self.question.id): 4}},
            format="json",
            REMOTE_ADDR="203.0.113.10",
        )
        response = AnonymousOrganizationFormSubmissionView.as_view()(request, form_id=self.form.id)
        self.assertEqual(response.status_code, 201)
        saved = AnonymousFormResponse.objects.get(form=self.form)
        self.assertEqual(saved.answers[str(self.question.id)], 4)
        field_names = {field.name for field in AnonymousFormResponse._meta.fields}
        self.assertNotIn("user", field_names)
        self.assertNotIn("respondent", field_names)
        self.assertNotIn("ip_address", field_names)

    def test_anonymous_submission_rejects_out_of_range_rating(self):
        request = self.factory.post(
            f"/api/organizations/forms/{self.form.id}/submit/",
            {"answers": {str(self.question.id): 9}},
            format="json",
        )
        response = AnonymousOrganizationFormSubmissionView.as_view()(request, form_id=self.form.id)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(AnonymousFormResponse.objects.filter(form=self.form).exists())

    def test_private_analytics_and_responses_are_not_visible_to_other_users(self):
        analytics_request = self.factory.get(f"/api/organizations/forms/{self.form.id}/analytics/")
        force_authenticate(analytics_request, user=self.other)
        analytics = OrganizationFormAnalyticsView.as_view()(analytics_request, form_id=self.form.id)
        self.assertEqual(analytics.status_code, 403)

        response_request = self.factory.get(f"/api/organizations/forms/{self.form.id}/responses/")
        force_authenticate(response_request, user=self.other)
        responses = OrganizationFormResponsesView.as_view()(response_request, form_id=self.form.id)
        self.assertEqual(responses.status_code, 403)

    def test_private_analytics_is_visible_to_organization_member(self):
        request = self.factory.get(f"/api/organizations/forms/{self.form.id}/analytics/")
        force_authenticate(request, user=self.owner)
        response = OrganizationFormAnalyticsView.as_view()(request, form_id=self.form.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["response_count"], 0)

    def test_unpublished_form_cannot_receive_anonymous_submissions(self):
        self.form.status = OrganizationForm.Status.DRAFT
        self.form.save(update_fields=["status"])
        request = self.factory.post(
            f"/api/organizations/forms/{self.form.id}/submit/",
            {"answers": {str(self.question.id): 4}},
            format="json",
        )
        response = AnonymousOrganizationFormSubmissionView.as_view()(request, form_id=self.form.id)
        self.assertEqual(response.status_code, 404)

    def test_organization_response_view_does_not_expose_submission_timestamp_or_identity(self):
        AnonymousFormResponse.objects.create(form=self.form, answers={str(self.question.id): 3})
        request = self.factory.get(f"/api/organizations/forms/{self.form.id}/responses/")
        force_authenticate(request, user=self.owner)
        response = OrganizationFormResponsesView.as_view()(request, form_id=self.form.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.data[0].keys()), {"answers"})

    def test_public_analytics_suppresses_small_answer_groups(self):
        self.form.visibility = OrganizationForm.Visibility.PUBLIC
        self.form.save(update_fields=["visibility"])
        choice = OrganizationFormQuestion.objects.create(
            form=self.form, prompt="Would you recommend the library?",
            question_type=OrganizationFormQuestion.Type.SINGLE_CHOICE,
            options=["Yes", "No"], position=1,
        )
        for index in range(10):
            AnonymousFormResponse.objects.create(
                form=self.form,
                answers={
                    str(self.question.id): 4,
                    str(choice.id): "Yes" if index < 9 else "No",
                },
            )
        request = self.factory.get(f"/api/organizations/forms/{self.form.id}/analytics/")
        force_authenticate(request, user=self.other)
        response = OrganizationFormAnalyticsView.as_view()(request, form_id=self.form.id)
        self.assertEqual(response.status_code, 200)
        choice_result = next(item for item in response.data["questions"] if item["question_id"] == str(choice.id))
        self.assertTrue(choice_result["suppressed"])
        self.assertNotIn("counts", choice_result)

    def test_public_analytics_never_returns_free_text_answers(self):
        self.form.visibility = OrganizationForm.Visibility.PUBLIC
        self.form.save(update_fields=["visibility"])
        text_question = OrganizationFormQuestion.objects.create(
            form=self.form, prompt="Describe your experience",
            question_type=OrganizationFormQuestion.Type.SHORT_TEXT, position=1,
        )
        for _ in range(10):
            AnonymousFormResponse.objects.create(
                form=self.form,
                answers={
                    str(self.question.id): 5,
                    str(text_question.id): "Highly identifying private text",
                },
            )
        request = self.factory.get(f"/api/organizations/forms/{self.form.id}/analytics/")
        force_authenticate(request, user=self.other)
        response = OrganizationFormAnalyticsView.as_view()(request, form_id=self.form.id)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Highly identifying private text", str(response.data))
        text_result = next(item for item in response.data["questions"] if item["question_id"] == str(text_question.id))
        self.assertEqual(text_result["answered_count"], 10)

    def test_other_organization_member_cannot_edit_this_organizations_form(self):
        other_organization = Organization.objects.create(
            organization_type=Organization.Type.INDUSTRY,
            legal_name="Other Company Limited",
            display_name="Other Company",
            address="99 Business Road",
            city="Lucknow",
            state="Uttar Pradesh",
            verified_at=timezone.now(),
            is_verified=True,
        )
        OrganizationMembership.objects.create(
            organization=other_organization, user=self.other,
            designation="HR Manager",
        )
        request = self.factory.patch(
            f"/api/organizations/forms/{self.form.id}/",
            {"status": "closed"},
            format="json",
        )
        force_authenticate(request, user=self.other)
        response = OrganizationFormDetailView.as_view()(request, form_id=self.form.id)
        self.assertEqual(response.status_code, 403)
        self.form.refresh_from_db()
        self.assertEqual(self.form.status, OrganizationForm.Status.PUBLISHED)


    def test_email_questions_are_always_optional(self):
        payload = _validate_question_payload({
            "prompt": "Contact email",
            "question_type": "email",
            "is_required": True,
        }, 0)
        self.assertFalse(payload["is_required"])

    def test_conditional_question_is_skipped_when_parent_answer_does_not_match(self):
        parent = OrganizationFormQuestion.objects.create(
            form=self.form,
            prompt="Is this about the library?",
            question_type=OrganizationFormQuestion.Type.SINGLE_CHOICE,
            options=["Yes", "No"],
            position=1,
        )
        child = OrganizationFormQuestion.objects.create(
            form=self.form,
            prompt="Describe the library issue",
            question_type=OrganizationFormQuestion.Type.SHORT_TEXT,
            is_required=True,
            position=2,
            show_if={"question_position": 1, "operator": "equals", "value": "Yes"},
        )
        answers = _validate_answers(self.form, {str(self.question.id): 3, str(parent.id): "No"})
        self.assertEqual(answers[str(parent.id)], "No")
        with self.assertRaises(ValidationError):
            _validate_answers(self.form, {str(self.question.id): 3, str(parent.id): "No", str(child.id): "Should not be accepted"})

    def test_server_enforces_configured_text_length(self):
        question = OrganizationFormQuestion.objects.create(
            form=self.form,
            prompt="Short explanation",
            question_type=OrganizationFormQuestion.Type.SHORT_TEXT,
            position=1,
            validation={"min_length": 5, "max_length": 8},
        )
        with self.assertRaises(ValidationError):
            _validate_answers(self.form, {str(self.question.id): 3, str(question.id): "bad"})
        result = _validate_answers(self.form, {str(self.question.id): 3, str(question.id): "valid"})
        self.assertEqual(result[str(question.id)], "valid")

    def test_bullet_list_is_content_not_a_respondent_answer(self):
        item = OrganizationFormQuestion.objects.create(
            form=self.form,
            prompt="Read before answering",
            question_type=OrganizationFormQuestion.Type.BULLET_LIST,
            options=["Keep reports factual", "Do not include personal identifiers"],
            position=1,
        )
        with self.assertRaises(ValidationError):
            _validate_answers(self.form, {str(self.question.id): 3, str(item.id): "forged answer"})

    def test_response_limit_closes_form_and_returns_custom_confirmation(self):
        self.form.max_responses = 1
        self.form.confirmation_message = "Your anonymous report has been received."
        self.form.save(update_fields=["max_responses", "confirmation_message"])
        request = self.factory.post(
            f"/api/organizations/forms/{self.form.id}/submit/",
            {"answers": {str(self.question.id): 4}},
            format="json",
        )
        response = AnonymousOrganizationFormSubmissionView.as_view()(request, form_id=self.form.id)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["confirmation_message"], "Your anonymous report has been received.")
        self.form.refresh_from_db()
        self.assertEqual(self.form.status, OrganizationForm.Status.CLOSED)
        self.assertFalse(self.form.allow_submissions)
        self.assertEqual(AnonymousFormResponse.objects.filter(form=self.form).count(), 1)


    def test_public_profile_lists_only_verified_active_organization_memberships(self):
        inactive = Organization.objects.create(
            organization_type=Organization.Type.INDUSTRY,
            legal_name="Unverified Company Ltd",
            display_name="Unverified Company",
            address="1 Test Road",
            city="Gorakhpur",
            state="Uttar Pradesh",
            verified_at=timezone.now(),
            is_verified=False,
        )
        OrganizationMembership.objects.create(
            organization=inactive, user=self.owner, designation="Director",
        )
        request = self.factory.get(f"/api/organizations/profiles/{self.owner.id}/")
        response = OrganizationPublicProfileView.as_view()(request, user_id=self.owner.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["display_name"] for item in response.data], ["Example College"])

    def test_question_structure_cannot_be_replaced_after_responses_exist(self):
        AnonymousFormResponse.objects.create(form=self.form, answers={str(self.question.id): 4})
        request = self.factory.patch(
            f"/api/organizations/forms/{self.form.id}/",
            {"questions": [{"prompt": "Replacement", "question_type": "short_text"}]},
            format="json",
        )
        force_authenticate(request, user=self.owner)
        response = OrganizationFormDetailView.as_view()(request, form_id=self.form.id)
        self.assertEqual(response.status_code, 400)
        self.assertTrue(OrganizationFormQuestion.objects.filter(pk=self.question.id).exists())

    def test_retention_command_deletes_only_expired_responses(self):
        old_response = AnonymousFormResponse.objects.create(
            form=self.form, answers={str(self.question.id): 2},
        )
        AnonymousFormResponse.objects.filter(pk=old_response.pk).update(
            submitted_at=timezone.now() - timedelta(days=31),
        )
        recent_response = AnonymousFormResponse.objects.create(
            form=self.form, answers={str(self.question.id): 4},
        )
        self.form.response_retention_days = 30
        self.form.save(update_fields=["response_retention_days"])
        call_command("purge_expired_form_responses")
        self.assertFalse(AnonymousFormResponse.objects.filter(pk=old_response.pk).exists())
        self.assertTrue(AnonymousFormResponse.objects.filter(pk=recent_response.pk).exists())


    def test_public_form_listing_does_not_expose_private_response_counts(self):
        AnonymousFormResponse.objects.create(form=self.form, answers={str(self.question.id): 4})
        request = self.factory.get("/api/organizations/forms/")
        response = OrganizationFormCollectionView.as_view()(request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["response_count"], None)



    def test_all_verified_organization_types_can_create_forms(self):
        user = User.objects.create_user(username="multi-org-representative", password="test-password")
        for organization_type in (
            Organization.Type.GOVERNMENT,
            Organization.Type.COLLEGE,
            Organization.Type.UNIVERSITY,
            Organization.Type.INDUSTRY,
        ):
            organization = Organization.objects.create(
                organization_type=organization_type,
                legal_name=f"{organization_type} legal entity",
                display_name=f"{organization_type.title()} workspace",
                address="1 Verified Road",
                city="Gorakhpur",
                state="Uttar Pradesh",
                verified_at=timezone.now(),
                is_verified=True,
            )
            OrganizationMembership.objects.create(
                organization=organization,
                user=user,
                designation="Authorized representative",
            )
            request = self.factory.post("/api/organizations/forms/", {
                "organization_id": str(organization.pk),
                "title": f"{organization_type.title()} feedback",
                "questions": [{"prompt": "Your feedback", "question_type": "long_text"}],
            }, format="json")
            force_authenticate(request, user=user)
            response = OrganizationFormCollectionView.as_view()(request)
            self.assertEqual(response.status_code, 201, organization_type)


    def test_name_questions_are_always_optional_to_preserve_anonymous_defaults(self):
        payload = _validate_question_payload({
            "prompt": "Your name",
            "question_type": "name",
            "is_required": True,
        }, 0)
        self.assertFalse(payload["is_required"])


    def test_public_analytics_suppresses_small_free_text_answer_groups(self):
        self.form.visibility = OrganizationForm.Visibility.PUBLIC
        self.form.save(update_fields=["visibility"])
        question = OrganizationFormQuestion.objects.create(
            form=self.form,
            prompt="Optional contact detail",
            question_type=OrganizationFormQuestion.Type.SHORT_TEXT,
            position=1,
        )
        for index in range(10):
            answers = {str(self.question.id): 3}
            if index < 2:
                answers[str(question.id)] = "a potentially identifying answer"
            AnonymousFormResponse.objects.create(form=self.form, answers=answers)
        request = self.factory.get(f"/api/organizations/forms/{self.form.id}/analytics/")
        response = OrganizationFormAnalyticsView.as_view()(request, form_id=self.form.id)
        self.assertEqual(response.status_code, 200)
        text_result = next(item for item in response.data["questions"] if item["question_id"] == str(question.id))
        self.assertTrue(text_result["suppressed"])
        self.assertNotIn("answered_count", text_result)
        self.assertNotIn("a potentially identifying answer", str(response.data))


    def test_form_department_scope_is_bounded(self):
        request = self.factory.post("/api/organizations/forms/", {
            "organization_id": str(self.organization.id),
            "title": "Department feedback",
            "department_label": "x" * 161,
            "questions": [{"prompt": "Feedback", "question_type": "long_text"}],
        }, format="json")
        force_authenticate(request, user=self.owner)
        response = OrganizationFormCollectionView.as_view()(request)
        self.assertEqual(response.status_code, 400)
        self.assertIn("department_label", response.data)
