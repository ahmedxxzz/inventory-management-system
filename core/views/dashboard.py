"""Main landing page and dashboard."""

from django.shortcuts import render

from core.models import Distributor, Notification


def dashboard(request):
    """Main landing page with sidebar navigation."""
    unseen_count = Notification.objects.filter(
        status=Notification.Status.UNSEEN
    ).count()
    distributors = Distributor.objects.order_by("name")
    return render(
        request,
        "core/dashboard.html",
        {"unseen_count": unseen_count, "distributors": distributors},
    )
