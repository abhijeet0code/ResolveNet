import math
import uuid
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Count, Exists, F, IntegerField, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework import generics, permissions, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.jwt_authentication import ResolveNetJWTAuthentication
from feedback_main.image_validation import validate_uploaded_image
from feedback_main.supabase_storage import delete_image, upload_image

from .models import (
    Post,
    PostMedia,
    Like,
    SavedPost,
    Comment,
    Suggestion,
    SuggestionReport,
    SuggestionUpvote,
)
from government.models import Department, DepartmentMembership, PostDepartmentAssignment

from .serializers import (
    CommentSerializer,
    PostSerializer,
    SuggestionManageSerializer,
    SuggestionSerializer,
    is_official,
)


AUTH_CLASSES = [ResolveNetJWTAuthentication]


class PostPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


def get_visible_post(post_id, user):
    """Return a non-removed post; drafts are visible only to their author."""
    post = get_object_or_404(
        Post.objects.exclude(status=Post.Status.REMOVED),
        id=post_id,
    )
    if post.status == Post.Status.DRAFT and post.author_id != user.pk:
        raise PermissionDenied("This draft is private to its author.")
    return post


def annotate_feed_queryset(queryset, user):
    """Annotate engagement and viewer state once for feed, profile and saved-post pages."""
    return queryset.annotate(
        feed_likes_count=Coalesce(
            Subquery(
                Like.objects.filter(post_id=OuterRef("pk"))
                .order_by().values("post_id")
                .annotate(total=Count("pk")).values("total")[:1]
            ), 0, output_field=IntegerField()
        ),
        feed_comments_count=Coalesce(
            Subquery(
                Comment.objects.filter(post_id=OuterRef("pk"))
                .order_by().values("post_id")
                .annotate(total=Count("pk")).values("total")[:1]
            ), 0, output_field=IntegerField()
        ),
        feed_suggestions_count=Coalesce(
            Subquery(
                Suggestion.objects.filter(
                    post_id=OuterRef("pk"), parent__isnull=True
                ).order_by().values("post_id")
                .annotate(total=Count("pk")).values("total")[:1]
            ), 0, output_field=IntegerField()
        ),
        feed_is_liked=Exists(Like.objects.filter(post_id=OuterRef("pk"), user=user)),
        feed_is_saved=Exists(SavedPost.objects.filter(post_id=OuterRef("pk"), user=user)),
    )


class PostListView(generics.ListAPIView):
    """Public feed — every published post, newest first."""

    serializer_class = PostSerializer
    pagination_class = PostPagination
    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = (
            Post.objects.filter(status=Post.Status.PUBLISHED)
            .select_related("author__profile")
            .prefetch_related(
                "media",
                "author__government_memberships__department",
                "department_assignments__department",
                "government_collaborations__department",
            )
        )
        return annotate_feed_queryset(queryset, self.request.user)


class MyPostsView(generics.ListAPIView):
    """Only the logged-in user's own posts — Profile page's Reports tab."""

    serializer_class = PostSerializer
    pagination_class = PostPagination
    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = (
            Post.objects.filter(author=self.request.user)
            .select_related("author__profile")
            .prefetch_related(
                "media",
                "author__government_memberships__department",
                "department_assignments__department",
                "government_collaborations__department",
            )
        )
        return annotate_feed_queryset(queryset, self.request.user)


class SavedPostsListView(generics.ListAPIView):
    """Posts the logged-in user has bookmarked — Profile page's Saved tab."""

    serializer_class = PostSerializer
    pagination_class = PostPagination
    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = (
            Post.objects.filter(saves__user=self.request.user)
            .filter(
                Q(status__in=(Post.Status.PUBLISHED, Post.Status.RESOLVED))
                | Q(author=self.request.user)
            )
            .exclude(status=Post.Status.REMOVED)
            .select_related("author__profile")
            .prefetch_related(
                "media",
                "author__government_memberships__department",
                "department_assignments__department",
                "government_collaborations__department",
            )
        )
        return annotate_feed_queryset(queryset, self.request.user)


class PostCreateView(APIView):
    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        images = request.FILES.getlist("images")

        if not images:
            return Response(
                {"images": "Please select at least one image."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(images) > 5:
            raise ValidationError({"images": "A post can contain at most 5 images."})
        extensions = [validate_uploaded_image(image) for image in images]

        caption = str(request.data.get("caption", "")).strip()
        if not caption:
            return Response(
                {"caption": "Caption is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(caption) > 5000:
            raise ValidationError({"caption": "Caption is limited to 5,000 characters."})

        location_name = str(request.data.get("location_name", "")).strip()
        city = str(request.data.get("city", "")).strip()
        state = str(request.data.get("state", "")).strip()
        if len(location_name) > 255 or len(city) > 100 or len(state) > 100:
            raise ValidationError({"location": "Location name, city or state exceeds its allowed length."})

        raw_latitude = request.data.get("latitude")
        raw_longitude = request.data.get("longitude")
        if bool(raw_latitude) != bool(raw_longitude):
            raise ValidationError({"location": "Latitude and longitude must be provided together."})
        latitude = longitude = None
        if raw_latitude and raw_longitude:
            try:
                latitude, longitude = float(raw_latitude), float(raw_longitude)
            except (TypeError, ValueError):
                raise ValidationError({"location": "Latitude and longitude must be valid numbers."})
            if not math.isfinite(latitude) or not math.isfinite(longitude):
                raise ValidationError({"location": "Latitude and longitude must be finite numbers."})
            if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
                raise ValidationError({"location": "Latitude must be between -90 and 90 and longitude between -180 and 180."})

        department = None
        department_id = request.data.get("department")
        if department_id not in (None, ""):
            department = get_object_or_404(
                Department.objects.filter(
                    is_active=True,
                    memberships__is_active=True,
                    memberships__user__is_active=True,
                ).distinct(),
                pk=department_id,
            )

        post = None
        uploaded_paths = []

        try:
            with transaction.atomic():
                post = Post.objects.create(
                    author=request.user,
                    caption=caption,
                    location_name=location_name,
                    city=city,
                    state=state,
                    latitude=latitude,
                    longitude=longitude,
                )

                # Department routing is optional at intake. If supplied, the server
                # validates the target against active, verified department memberships.
                if department is not None:
                    PostDepartmentAssignment.objects.create(
                        post=post,
                        department=department,
                        assigned_by=request.user,
                    )

                for position, (image, extension) in enumerate(zip(images, extensions)):
                    image_path = (
                        f"users/{request.user.id}/"
                        f"posts/{post.id}/"
                        f"{uuid.uuid4().hex}{extension}"
                    )

                    upload_image(bucket="post-images", path=image_path, image=image)
                    uploaded_paths.append(image_path)

                    PostMedia.objects.create(
                        post=post,
                        storage_bucket="post-images",
                        storage_path=image_path,
                        mime_type=image.content_type,
                        position=position,
                    )

        except Exception:
            for path in uploaded_paths:
                try:
                    delete_image(bucket="post-images", path=path)
                except Exception:
                    pass
            raise

        # Notify the department mailbox and every currently authorised official.
        if department is not None:
            recipients = list(
                DepartmentMembership.objects.filter(
                    department=department, is_active=True, user__is_active=True
                ).values_list("user__email", flat=True)
            )
            if department.notification_email:
                recipients.append(department.notification_email)
            recipients = list(dict.fromkeys(email for email in recipients if email))
            if recipients:
                send_mail(
                    "ResolveNet: new complaint assigned to your department",
                    f"A new complaint has been registered for {department.name}. Complaint ID: {post.pk}",
                    settings.DEFAULT_FROM_EMAIL,
                    recipients,
                    fail_silently=True,
                )

        serializer = PostSerializer(post, context={"request": request})
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class PostLikeToggleView(APIView):
    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, post_id):
        post = get_visible_post(post_id, request.user)
        like = Like.objects.filter(post=post, user=request.user).first()

        if like:
            like.delete()
            liked = False
        else:
            Like.objects.create(post=post, user=request.user)
            liked = True

        return Response(
            {"liked": liked, "likes_count": post.likes.count()},
            status=status.HTTP_200_OK,
        )


class PostSaveToggleView(APIView):
    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, post_id):
        post = get_visible_post(post_id, request.user)
        saved = SavedPost.objects.filter(post=post, user=request.user).first()

        if saved:
            saved.delete()
            is_saved = False
        else:
            SavedPost.objects.create(post=post, user=request.user)
            is_saved = True

        return Response({"saved": is_saved}, status=status.HTTP_200_OK)


class CommentListCreateView(generics.ListCreateAPIView):
    serializer_class = CommentSerializer
    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        get_visible_post(self.kwargs["post_id"], self.request.user)
        return Comment.objects.filter(
            post_id=self.kwargs["post_id"]
        ).select_related("author__profile")

    def perform_create(self, serializer):
        post = get_visible_post(self.kwargs["post_id"], self.request.user)
        text = self.request.data.get("text", "").strip()
        if not text:
            raise ValidationError({"text": "Comment can't be empty."})
        serializer.save(post=post, author=self.request.user, text=text)


# ---------------------------------------------------------------------------
# Suggestions
# ---------------------------------------------------------------------------

def annotate_suggestions(queryset, user):
    """Counts + 'meri vote kya hai?' ek hi query mein (N+1 se bachne ke liye)."""
    return queryset.select_related("author__profile").annotate(
        upvotes_total=Count("upvotes", filter=Q(upvotes__value=1), distinct=True),
        downvotes_total=Count("upvotes", filter=Q(upvotes__value=-1), distinct=True),
        replies_total=Count("replies", distinct=True),
        my_vote_value=Subquery(
            SuggestionUpvote.objects.filter(
                suggestion=OuterRef("pk"), user=user
            ).values("value")[:1]
        ),
    )


class SuggestionListCreateView(generics.ListCreateAPIView):
    """
    GET: post ke top-level suggestions (sabse zyada upvote pehle).
         ?category=citizen se ek tab ki suggestions.
    POST: nayi suggestion — title, description, needs, category, role_tag.
    """

    serializer_class = SuggestionSerializer
    pagination_class = PostPagination
    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        get_visible_post(self.kwargs["post_id"], self.request.user)
        qs = Suggestion.objects.filter(
            post_id=self.kwargs["post_id"], parent__isnull=True
        )

        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category=category)

        qs = annotate_suggestions(qs, self.request.user)
        # sabse zyada (up - down) wali suggestion upar
        return qs.annotate(score=F("upvotes_total") - F("downvotes_total")).order_by(
            "-score", "created_at"
        )

    def perform_create(self, serializer):
        post = get_visible_post(self.kwargs["post_id"], self.request.user)

        # naya form "description" bhejta hai, purana modal sirf "text"
        description = (
            self.request.data.get("description") or self.request.data.get("text") or ""
        ).strip()
        if not description:
            raise ValidationError({"description": "Description can't be empty."})

        requested_category = serializer.validated_data.get("category", Suggestion.Category.CITIZEN)
        if requested_category == Suggestion.Category.GOVERNMENT:
            is_assigned_official = self.request.user.government_memberships.filter(
                is_active=True,
                department__is_active=True,
                department__complaint_assignments__post=post,
            ).exists()
            if not is_assigned_official:
                raise PermissionDenied("Only a verified official from the assigned department can publish a government suggestion.")

        serializer.save(
            post=post,
            author=self.request.user,
            description=description,
            text=description[:1000],
        )


class SuggestionReplyListCreateView(generics.ListCreateAPIView):
    """GET: ek suggestion ke replies (purane pehle). POST: reply."""

    serializer_class = SuggestionSerializer
    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        target = get_object_or_404(Suggestion, id=self.kwargs["suggestion_id"])
        get_visible_post(target.post_id, self.request.user)
        qs = Suggestion.objects.filter(parent_id=self.kwargs["suggestion_id"])
        return annotate_suggestions(qs, self.request.user).order_by("created_at")

    def perform_create(self, serializer):
        target = get_object_or_404(Suggestion, id=self.kwargs["suggestion_id"])
        get_visible_post(target.post_id, self.request.user)
        # reply ka reply bhi original suggestion ke neeche hi jaayega (1 level deep)
        root = target.parent or target
        text = self.request.data.get("text", "").strip()
        if not text:
            raise ValidationError({"text": "Reply can't be empty."})
        serializer.save(post=root.post, parent=root, author=self.request.user, text=text)


def apply_vote(suggestion, user, value):
    """
    value: 1 (upvote) ya -1 (downvote).
    Wahi button dobara dabaya to vote hat jata hai, doosra dabaya to vote badal jata hai.
    Return: meri nayi vote (1, -1 ya 0).
    """
    vote = SuggestionUpvote.objects.filter(suggestion=suggestion, user=user).first()

    if vote and vote.value == value:
        vote.delete()
        return 0

    if vote:
        vote.value = value
        vote.save(update_fields=["value"])
        return value

    SuggestionUpvote.objects.create(suggestion=suggestion, user=user, value=value)
    return value


def vote_counts(suggestion):
    votes = suggestion.upvotes
    return votes.filter(value=1).count(), votes.filter(value=-1).count()


class SuggestionVoteView(APIView):
    """POST /api/posts/suggestions/<id>/vote/   body: {"value": 1} ya {"value": -1}"""

    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, suggestion_id):
        suggestion = get_object_or_404(Suggestion, id=suggestion_id)
        get_visible_post(suggestion.post_id, request.user)

        try:
            value = int(request.data.get("value"))
        except (TypeError, ValueError):
            value = None
        if value not in (1, -1):
            raise ValidationError({"value": "value 1 (up) ya -1 (down) honi chahiye."})

        my_vote = apply_vote(suggestion, request.user, value)
        upvotes, downvotes = vote_counts(suggestion)

        return Response(
            {"my_vote": my_vote, "upvotes_count": upvotes, "downvotes_count": downvotes},
            status=status.HTTP_200_OK,
        )


class SuggestionUpvoteToggleView(APIView):
    """Purana endpoint — ab bhi chalta hai (sirf upvote toggle)."""

    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, suggestion_id):
        suggestion = get_object_or_404(Suggestion, id=suggestion_id)
        get_visible_post(suggestion.post_id, request.user)

        my_vote = apply_vote(suggestion, request.user, 1)
        upvotes, downvotes = vote_counts(suggestion)

        return Response(
            {
                "upvoted": my_vote == 1,
                "upvotes_count": upvotes,
                "downvotes_count": downvotes,
            },
            status=status.HTTP_200_OK,
        )


class SuggestionDetailView(generics.DestroyAPIView):
    """DELETE /api/posts/suggestions/<id>/ — sirf apni suggestion/reply delete ho sakti hai."""

    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]
    queryset = Suggestion.objects.all()
    lookup_field = "id"
    lookup_url_kwarg = "suggestion_id"

    def perform_destroy(self, instance):
        get_visible_post(instance.post_id, self.request.user)
        if instance.author_id != self.request.user.id:
            raise PermissionDenied("You can only delete your own suggestion.")
        instance.delete()


class SuggestionReportView(APIView):
    """POST /api/posts/suggestions/<id>/report/ — admin me SuggestionReport me dikhega."""

    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, suggestion_id):
        suggestion = get_object_or_404(Suggestion, id=suggestion_id)
        get_visible_post(suggestion.post_id, request.user)

        if suggestion.author_id == request.user.id:
            raise ValidationError({"error": "You can't report your own suggestion."})

        SuggestionReport.objects.get_or_create(
            suggestion=suggestion, reporter=request.user
        )
        return Response({"reported": True}, status=status.HTTP_200_OK)


class SuggestionManageView(APIView):
    """PATCH /api/posts/suggestions/<id>/manage/ — sirf official: approx budget / time badalna."""

    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, suggestion_id):
        suggestion = get_object_or_404(Suggestion, id=suggestion_id)
        get_visible_post(suggestion.post_id, request.user)
        # Require an active membership in a department assigned to this complaint.
        has_department_access = request.user.government_memberships.filter(
            is_active=True,
            department__is_active=True,
            department__complaint_assignments__post=suggestion.post,
        ).exists()
        if not has_department_access:
            raise PermissionDenied("Your department is not assigned to this complaint.")
        serializer = SuggestionManageSerializer(suggestion, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


# ---------------------------------------------------------------------------
# Trending + single post
# ---------------------------------------------------------------------------

TRENDING_DAYS = 7
TRENDING_LIMIT = 12


class PostTrendingView(generics.ListAPIView):
    """Pichhle 7 din mein sabse zyada likes + suggestions wale posts (Search page ke liye)."""

    serializer_class = PostSerializer
    pagination_class = None
    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        since = timezone.now() - timedelta(days=TRENDING_DAYS)
        return (
            Post.objects.filter(status=Post.Status.PUBLISHED)
            .select_related("author__profile")
            .prefetch_related("media")
            .annotate(
                recent_likes=Count(
                    "likes", filter=Q(likes__created_at__gte=since), distinct=True
                ),
                recent_suggestions=Count(
                    "suggestions", filter=Q(suggestions__created_at__gte=since), distinct=True
                ),
            )
            .annotate(score=F("recent_likes") + F("recent_suggestions"))
            .order_by("-score", "-created_at")[:TRENDING_LIMIT]
        )


class PostDetailView(generics.RetrieveAPIView):
    """Ek single post — search result ya share link kholne ke liye."""

    serializer_class = PostSerializer
    authentication_classes = AUTH_CLASSES
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "id"
    lookup_url_kwarg = "post_id"

    def get_queryset(self):
        # Drafts are private to their author even when someone guesses the UUID.
        return (
            Post.objects.filter(
                Q(status__in=(Post.Status.PUBLISHED, Post.Status.RESOLVED))
                | Q(author=self.request.user)
            )
            .exclude(status=Post.Status.REMOVED)
            .select_related("author__profile")
            .prefetch_related("media")
        )