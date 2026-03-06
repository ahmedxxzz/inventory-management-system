"""Context processors for the core app."""

from core.models import Notification


def notification_count(request):
    """Add unseen notification count to every template context."""
    count = Notification.objects.filter(status=Notification.Status.UNSEEN).count()
    return {"unseen_notification_count": count}
