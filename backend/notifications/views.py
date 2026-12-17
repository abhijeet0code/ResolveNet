from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.jwt_authentication import ResolveNetJWTAuthentication

from .models import Notification
from .serializers import NotificationSerializer


class NotificationListView(APIView):
    authentication_classes = [ResolveNetJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        cutoff = timezone.now() - timedelta(days=30)
        queryset = (
            Notification.objects.filter(
                recipient=request.user,
                created_at__gte=cutoff,
            )
            .select_related("actor", "actor__profile")
            .order_by("-created_at")[:100]
        )
        unread_count = Notification.objects.filter(
            recipient=request.user,
            created_at__gte=cutoff,
            read_at__isnull=True,
        ).count()
        return Response({
            "results": NotificationSerializer(queryset, many=True).data,
            "unread_count": unread_count,
            "retention_days": 30,
        })


class NotificationReadView(APIView):
    authentication_classes = [ResolveNetJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, notification_id):
        notification = get_object_or_404(
            Notification.objects.filter(recipient=request.user),
            pk=notification_id,
        )
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return Response({"id": notification.pk, "is_read": True})


class NotificationReadAllView(APIView):
    authentication_classes = [ResolveNetJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        cutoff = timezone.now() - timedelta(days=30)
        updated = Notification.objects.filter(
            recipient=request.user,
            created_at__gte=cutoff,
            read_at__isnull=True,
        ).update(read_at=timezone.now())
        return Response({"updated": updated}, status=status.HTTP_200_OK)
