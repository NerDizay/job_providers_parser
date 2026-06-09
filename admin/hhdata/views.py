from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpRequest, JsonResponse
from django.views.decorators.http import require_GET

from .models import AdminNotification


@staff_member_required
@require_GET
def poll_notifications(request: HttpRequest) -> JsonResponse:
    notifications = list(
        AdminNotification.objects.filter(user=request.user, is_read=False).order_by("id")[:20]
    )
    if notifications:
        AdminNotification.objects.filter(
            pk__in=[notification.pk for notification in notifications]
        ).update(is_read=True)

    return JsonResponse(
        {
            "notifications": [
                {
                    "id": notification.pk,
                    "level": notification.level,
                    "message": notification.message,
                }
                for notification in notifications
            ]
        }
    )
