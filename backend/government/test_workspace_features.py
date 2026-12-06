from django.core.cache import cache
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.jwt_authentication import issue_access_token
from posts.models import Post, Suggestion
from accounts.models import Profile
from .models import (
    Department, DepartmentMembership, PostDepartmentAssignment,
    ComplaintStatusHistory, OfficialResponse, GovernmentCollaboration,
    DepartmentFollow, OfficialFollow,
)

User = get_user_model()


class GovernmentWorkspaceFeatureTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.citizen = User.objects.create_user(
            username="citizen@example.com",
            email="citizen@example.com",
            password="Strong-Test-Password-2026!",
        )
        self.official = User.objects.create_user(
            username="official@example.gov.in",
            email="official@example.gov.in",
            password="Strong-Test-Password-2026!",
        )
        self.other_official = User.objects.create_user(
            username="other-official@example.gov.in",
            email="other-official@example.gov.in",
            password="Strong-Test-Password-2026!",
        )
        self.department = Department.objects.create(
            name="Municipal Engineering",
            slug="municipal-engineering",
            city="Gorakhpur",
            state="Uttar Pradesh",
            jurisdiction="City-wide municipal roads",
        )
        self.other_department = Department.objects.create(
            name="Water Department",
            slug="water-department",
            city="Gorakhpur",
            state="Uttar Pradesh",
        )
        DepartmentMembership.objects.create(
            user=self.official,
            department=self.department,
            designation="Assistant Engineer",
        )
        DepartmentMembership.objects.create(
            user=self.other_official,
            department=self.other_department,
            designation="Water Officer",
        )
        self.post = Post.objects.create(
            author=self.citizen,
            caption="Repair the damaged road near the market.",
            city="Gorakhpur",
            state="Uttar Pradesh",
        )
        self.assignment = PostDepartmentAssignment.objects.create(
            post=self.post,
            department=self.department,
            assigned_by=self.citizen,
        )
        self.other_post = Post.objects.create(
            author=self.citizen,
            caption="Fix the water supply issue.",
            city="Gorakhpur",
            state="Uttar Pradesh",
        )
        self.other_assignment = PostDepartmentAssignment.objects.create(
            post=self.other_post,
            department=self.other_department,
            assigned_by=self.citizen,
        )

    def authenticate(self, user):
        token, _ = issue_access_token(user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_department_directory_exposes_department_name_and_jurisdiction(self):
        self.authenticate(self.citizen)
        response = self.client.get("/api/government/departments/")
        self.assertEqual(response.status_code, 200)
        department = next(item for item in response.data if item["id"] == self.department.id)
        self.assertEqual(department["name"], "Municipal Engineering")
        self.assertEqual(department["jurisdiction"], "City-wide municipal roads")
        self.assertNotIn("official_name", department)

    def test_only_matching_verified_official_sees_the_department_tag(self):
        self.authenticate(self.citizen)
        citizen_response = self.client.get("/api/posts/")
        citizen_posts = citizen_response.data["results"]
        citizen_post = next(item for item in citizen_posts if item["id"] == str(self.post.id))
        self.assertEqual(citizen_post["government_departments"], [])

        self.authenticate(self.official)
        official_response = self.client.get("/api/posts/")
        official_posts = official_response.data["results"]
        official_post = next(item for item in official_posts if item["id"] == str(self.post.id))
        self.assertEqual(official_post["government_departments"][0]["name"], "Municipal Engineering")

    def test_official_inbox_is_scoped_to_active_department_memberships(self):
        self.authenticate(self.official)
        response = self.client.get("/api/government/inbox/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data], [self.assignment.id])
        self.assertNotIn(self.other_assignment.id, [item["id"] for item in response.data])

    def test_dashboard_counts_only_the_officials_departments(self):
        self.authenticate(self.official)
        response = self.client.get("/api/government/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total"], 1)
        self.assertEqual(response.data["registered"], 1)
        self.assertEqual(response.data["departments"][0]["id"], self.department.id)

    def test_official_can_update_status_and_audit_history_is_created(self):
        self.authenticate(self.official)
        response = self.client.patch(
            f"/api/government/assignments/{self.assignment.id}/status/",
            {"status": "in_progress", "note": "Inspection started."},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assignment.refresh_from_db()
        self.assertEqual(self.assignment.status, PostDepartmentAssignment.Status.IN_PROGRESS)
        history = ComplaintStatusHistory.objects.get(assignment=self.assignment)
        self.assertEqual(history.previous_status, PostDepartmentAssignment.Status.REGISTERED)
        self.assertEqual(history.new_status, PostDepartmentAssignment.Status.IN_PROGRESS)
        self.assertEqual(history.changed_by, self.official)

    def test_official_cannot_update_another_departments_assignment(self):
        self.authenticate(self.official)
        response = self.client.patch(
            f"/api/government/assignments/{self.other_assignment.id}/status/",
            {"status": "completed"},
            format="json",
        )
        self.assertEqual(response.status_code, 404)
        self.other_assignment.refresh_from_db()
        self.assertEqual(self.other_assignment.status, PostDepartmentAssignment.Status.REGISTERED)

    def test_citizen_cannot_update_government_complaint_status(self):
        self.authenticate(self.citizen)
        response = self.client.patch(
            f"/api/government/assignments/{self.assignment.id}/status/",
            {"status": "completed"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_official_response_is_created_and_pinned(self):
        self.authenticate(self.official)
        response = self.client.post(
            f"/api/government/assignments/{self.assignment.id}/responses/",
            {"body": "Our team has inspected the complaint and scheduled repairs."},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["is_pinned"])
        saved = OfficialResponse.objects.get(assignment=self.assignment)
        self.assertTrue(saved.is_pinned)
        self.assertEqual(saved.author, self.official)
        self.assertEqual(response.data["department_name"], "Municipal Engineering")
        self.assertEqual(response.data["department_jurisdiction"], "City-wide municipal roads")
        self.assertNotIn("author_name", response.data)

    def test_citizen_cannot_create_official_response(self):
        self.authenticate(self.citizen)
        response = self.client.post(
            f"/api/government/assignments/{self.assignment.id}/responses/",
            {"body": "I am pretending to be an official."},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(OfficialResponse.objects.filter(assignment=self.assignment).exists())

    def test_verified_official_can_create_department_collaboration(self):
        self.authenticate(self.official)
        response = self.client.post(
            "/api/government/collaborations/",
            {
                "department": self.department.id,
                "post": str(self.post.id),
                "title": "Road repair coordination",
                "description": "Coordinate the repair schedule with the municipal road team.",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(GovernmentCollaboration.objects.filter(
            department=self.department,
            post=self.post,
            created_by=self.official,
        ).exists())
        duplicate = self.client.post("/api/government/collaborations/", {
            "department": self.department.id, "post": str(self.post.id),
            "title": "Duplicate road repair coordination",
            "description": "A second collaboration by the same department must be rejected.",
        }, format="json")
        self.assertEqual(duplicate.status_code, 400)
        public_list = self.client.get(f"/api/government/collaborations/?post={self.post.id}")
        self.assertEqual(public_list.status_code, 200)
        self.assertEqual(len(public_list.data), 1)
        self.authenticate(self.citizen)
        citizen_public_list = self.client.get(f"/api/government/collaborations/?post={self.post.id}")
        self.assertEqual(citizen_public_list.status_code, 200)
        self.assertEqual(len(citizen_public_list.data), 1)
        self.assertEqual(citizen_public_list.data[0]["department_name"], "Municipal Engineering")

    def test_official_can_only_collaborate_with_their_own_tagged_department(self):
        self.authenticate(self.other_official)
        response = self.client.post("/api/government/collaborations/", {
            "department": self.department.id, "post": str(self.post.id),
            "title": "Cross-department attempt", "description": "An official from another department must be denied.",
        }, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(GovernmentCollaboration.objects.exists())

    def test_unverified_government_occupation_does_not_grant_collaboration(self):
        applicant = User.objects.create_user(
            username="applicant@example.gov.in", email="applicant@example.gov.in",
            password="Strong-Test-Password-2026!",
        )
        Profile.objects.create(user=applicant, occupation=Profile.Occupation.GOVERNMENT_OFFICIAL)
        self.authenticate(applicant)
        response = self.client.post("/api/government/collaborations/", {
            "department": self.department.id, "post": str(self.post.id),
            "title": "Unverified attempt", "description": "Occupation alone must not grant permissions.",
        }, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(GovernmentCollaboration.objects.exists())

    def test_department_collaboration_can_be_created_for_top_level_suggestion(self):
        suggestion = Suggestion.objects.create(
            post=self.post, author=self.citizen, text="Install reflective road markers",
            title="Reflective road markers", description="Install markers at the dangerous turn."
        )
        self.authenticate(self.official)
        response = self.client.post("/api/government/collaborations/", {
            "department": self.department.id, "post": str(self.post.id),
            "suggestion": str(suggestion.id), "title": "Department support",
            "description": "Our department will assess and coordinate this proposal.",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(str(response.data["suggestion"]), str(suggestion.id))

    def test_department_cannot_collaborate_with_unassigned_complaint(self):
        self.authenticate(self.official)
        response = self.client.post("/api/government/collaborations/", {
            "department": self.department.id, "post": str(self.other_post.id),
            "title": "Wrong department", "description": "This must not be accepted.",
        }, format="json")
        self.assertEqual(response.status_code, 403)

    def test_reply_cannot_be_collaborated_with(self):
        root = Suggestion.objects.create(post=self.post, author=self.citizen, text="Root idea")
        reply = Suggestion.objects.create(post=self.post, author=self.citizen, parent=root, text="Reply")
        self.authenticate(self.official)
        response = self.client.post("/api/government/collaborations/", {
            "department": self.department.id, "post": str(self.post.id),
            "suggestion": str(reply.id), "title": "Reply collaboration",
            "description": "Replies are not valid collaboration targets.",
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(GovernmentCollaboration.objects.filter(suggestion=reply).exists())

    def test_citizen_cannot_create_department_collaboration(self):
        self.authenticate(self.citizen)
        response = self.client.post(
            "/api/government/collaborations/",
            {
                "department": self.department.id,
                "post": str(self.post.id),
                "title": "Unauthorised collaboration",
                "description": "A non-official must not create this government collaboration.",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(GovernmentCollaboration.objects.exists())

    def test_user_can_toggle_follow_for_verified_department_only(self):
        unverified = Department.objects.create(
            name="Not Yet Verified",
            slug="not-yet-verified",
            city="Gorakhpur",
            state="Uttar Pradesh",
        )
        self.authenticate(self.citizen)
        first = self.client.post(f"/api/government/departments/{self.department.id}/follow/")
        second = self.client.post(f"/api/government/departments/{self.department.id}/follow/")
        denied = self.client.post(f"/api/government/departments/{unverified.id}/follow/")
        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.data["following"])
        self.assertFalse(second.data["following"])
        self.assertEqual(denied.status_code, 404)
        self.assertFalse(DepartmentFollow.objects.filter(user=self.citizen).exists())

    def test_user_can_toggle_follow_for_verified_official_only(self):
        self.authenticate(self.citizen)
        first = self.client.post(f"/api/government/officials/{self.official.id}/follow/")
        second = self.client.post(f"/api/government/officials/{self.official.id}/follow/")
        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.data["following"])
        self.assertFalse(second.data["following"])
        self.assertFalse(OfficialFollow.objects.filter(follower=self.citizen).exists())

    def test_complaint_author_can_assign_only_verified_department(self):
        unverified = Department.objects.create(
            name="Unverified Office",
            slug="unverified-office",
        )
        self.authenticate(self.citizen)
        valid = self.client.post(
            f"/api/government/posts/{self.other_post.id}/assign-department/",
            {"department": self.department.id},
            format="json",
        )
        invalid = self.client.post(
            f"/api/government/posts/{self.other_post.id}/assign-department/",
            {"department": unverified.id},
            format="json",
        )
        self.assertEqual(valid.status_code, 201)
        self.assertEqual(invalid.status_code, 404)

    def test_user_cannot_assign_someone_elses_complaint(self):
        another_user = User.objects.create_user(
            username="another-citizen@example.com",
            email="another-citizen@example.com",
            password="Strong-Test-Password-2026!",
        )
        self.authenticate(another_user)
        response = self.client.post(
            f"/api/government/posts/{self.post.id}/assign-department/",
            {"department": self.department.id},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
