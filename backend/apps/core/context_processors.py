def system_context(request):
    unread_count = 0

    if request.user.is_authenticated:
        try:
            from apps.notifications.services.notification_service import (
                NotificationService,
            )

            unread_count = NotificationService.unread_count(request.user)
        except Exception:
            pass

    return {
        "APP_NAME": "Collabix",
        "COMPANY_NAME": "Collabix Internal",
        "unread_count": unread_count,
    }
