"""Middleware to periodically generate notifications (debounced to once per hour)."""

import time

from core.services.notification_service import generate_all_notifications

_INTERVAL = 3600  # seconds (1 hour)


class NotificationMiddleware:
    """Run generate_all_notifications() at most once per hour, on incoming requests."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        last_run = request.session.get("_notif_last_run", 0)
        now = time.time()
        if now - last_run >= _INTERVAL:
            generate_all_notifications()
            request.session["_notif_last_run"] = now
        return self.get_response(request)
