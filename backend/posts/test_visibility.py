from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from posts.models import Post
from posts.views import (
    CommentListCreateView,
    PostDetailView,
    PostLikeToggleView,
    PostSaveToggleView,
    SuggestionListCreateView,
)


class PostDetailVisibilityTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.author = User.objects.create_user(
            username="post-author",
            email="author@example.com",
            password="Strong-Test-Password-2026!",
        )
        self.viewer = User.objects.create_user(
            username="post-viewer",
            email="viewer@example.com",
            password="Strong-Test-Password-2026!",
        )

    def get_detail(self, post, user):
        request = self.factory.get(f"/api/posts/{post.pk}/")
        force_authenticate(request, user=user)
        return PostDetailView.as_view()(request, post_id=post.pk)

    def test_draft_is_visible_to_its_author(self):
        post = Post.objects.create(
            author=self.author,
            caption="Private draft",
            status=Post.Status.DRAFT,
        )
        response = self.get_detail(post, self.author)
        self.assertEqual(response.status_code, 200)

    def test_draft_is_not_visible_to_another_authenticated_user(self):
        post = Post.objects.create(
            author=self.author,
            caption="Private draft",
            status=Post.Status.DRAFT,
        )
        response = self.get_detail(post, self.viewer)
        self.assertEqual(response.status_code, 404)

    def test_published_and_resolved_posts_remain_visible(self):
        for state in (Post.Status.PUBLISHED, Post.Status.RESOLVED):
            with self.subTest(status=state):
                post = Post.objects.create(
                    author=self.author,
                    caption=f"Public {state} post",
                    status=state,
                )
                response = self.get_detail(post, self.viewer)
                self.assertEqual(response.status_code, 200)

    def test_removed_post_is_not_visible_even_to_its_author(self):
        post = Post.objects.create(
            author=self.author,
            caption="Removed post",
            status=Post.Status.REMOVED,
        )
        response = self.get_detail(post, self.author)
        self.assertEqual(response.status_code, 404)

    def test_other_users_cannot_interact_with_a_draft_by_guessing_its_uuid(self):
        post = Post.objects.create(
            author=self.author,
            caption="Private draft",
            status=Post.Status.DRAFT,
        )
        cases = (
            (PostLikeToggleView, "post"),
            (PostSaveToggleView, "post"),
            (CommentListCreateView, "get"),
            (CommentListCreateView, "post"),
            (SuggestionListCreateView, "get"),
            (SuggestionListCreateView, "post"),
        )
        for view, method in cases:
            with self.subTest(view=view.__name__, method=method):
                if method == "get":
                    request = self.factory.get(f"/api/posts/{post.pk}/comments/")
                else:
                    payload = {"text": "A comment"} if view is CommentListCreateView else {"description": "A suggestion"}
                    request = self.factory.post(
                        f"/api/posts/{post.pk}/",
                        payload,
                        format="json",
                    )
                force_authenticate(request, user=self.viewer)
                if view in (PostLikeToggleView, PostSaveToggleView):
                    response = view.as_view()(request, post_id=post.pk)
                else:
                    response = view.as_view()(request, post_id=post.pk)
                self.assertEqual(response.status_code, 403)
