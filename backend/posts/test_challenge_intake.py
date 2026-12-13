from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from government.models import Department, DepartmentMembership, PostDepartmentAssignment
from posts.models import Post
from posts.views import PostCreateView


class CitizenChallengeIntakeTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.citizen = User.objects.create_user(
            username="citizen-intake@example.com",
            email="citizen-intake@example.com",
            password="not-a-real-password",
        )

    @patch("posts.views.upload_image")
    @patch("posts.views.validate_uploaded_image", return_value=".jpg")
    def test_citizen_can_submit_challenge_without_department_preassignment(self, _validate, _upload):
        request = self.factory.post(
            "/api/posts/create/",
            {
                "caption": "A damaged public hand pump needs repair.",
                "city": "Gorakhpur",
                "state": "Uttar Pradesh",
                "images": SimpleUploadedFile("evidence.jpg", b"test-image", content_type="image/jpeg"),
            },
            format="multipart",
        )
        force_authenticate(request, user=self.citizen)

        response = PostCreateView.as_view()(request)

        self.assertEqual(response.status_code, 201)
        post = Post.objects.get()
        self.assertEqual(post.caption, "A damaged public hand pump needs repair.")
        self.assertFalse(PostDepartmentAssignment.objects.filter(post=post).exists())

    @patch("posts.views.upload_image")
    @patch("posts.views.validate_uploaded_image", return_value=".jpg")
    def test_citizen_can_optionally_route_to_an_active_verified_department(self, _validate, _upload):
        department = Department.objects.create(name="Water Department", slug="water-department")
        official = User.objects.create_user(
            username="water-official@example.gov.in",
            email="water-official@example.gov.in",
            password="not-a-real-password",
        )
        DepartmentMembership.objects.create(user=official, department=department, designation="Officer")
        request = self.factory.post(
            "/api/posts/create/",
            {
                "caption": "A public hand pump needs repair.",
                "department": str(department.pk),
                "images": SimpleUploadedFile("evidence.jpg", b"test-image", content_type="image/jpeg"),
            },
            format="multipart",
        )
        force_authenticate(request, user=self.citizen)

        response = PostCreateView.as_view()(request)

        self.assertEqual(response.status_code, 201)
        post = Post.objects.get()
        self.assertTrue(PostDepartmentAssignment.objects.filter(post=post, department=department).exists())

    @patch("posts.views.upload_image")
    @patch("posts.views.validate_uploaded_image", return_value=".jpg")
    def test_citizen_cannot_route_to_an_unverified_department(self, _validate, _upload):
        department = Department.objects.create(name="Unverified Department", slug="unverified-department")
        request = self.factory.post(
            "/api/posts/create/",
            {
                "caption": "A public issue needs attention.",
                "department": str(department.pk),
                "images": SimpleUploadedFile("evidence.jpg", b"test-image", content_type="image/jpeg"),
            },
            format="multipart",
        )
        force_authenticate(request, user=self.citizen)

        response = PostCreateView.as_view()(request)

        self.assertEqual(response.status_code, 404)
        self.assertFalse(Post.objects.exists())
