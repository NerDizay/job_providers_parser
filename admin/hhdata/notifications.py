from django.contrib.auth import get_user_model

from .models import AdminNotification

User = get_user_model()


def notify_user(user_id: int, level: str, message: str) -> AdminNotification:
    return AdminNotification.objects.create(
        user_id=user_id,
        level=level,
        message=message,
    )
