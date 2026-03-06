"""Notification views."""

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from core.models import (
    CustomerDistributorAccount,
    Distributor,
    Notification,
    Product,
)


def notification_list(request):
    """List notifications with optional type and distributor filters."""
    notif_type = request.GET.get("type", "")
    dist_id = request.GET.get("dist", "")

    qs = Notification.objects.order_by("-date", "-pk")

    if notif_type:
        qs = qs.filter(type=notif_type)

    if dist_id:
        # late_payment reference_id → CustomerDistributorAccount → distributor
        late_acct_ids = list(
            CustomerDistributorAccount.objects.filter(
                distributor_id=dist_id
            ).values_list("pk", flat=True)
        )
        # low_stock reference_id → Product → distributor
        product_ids = list(
            Product.objects.filter(
                distributor_id=dist_id
            ).values_list("pk", flat=True)
        )
        qs = qs.filter(
            Q(type=Notification.Type.LATE_PAYMENT, reference_id__in=late_acct_ids)
            | Q(type=Notification.Type.LOW_STOCK, reference_id__in=product_ids)
        )

    return render(
        request,
        "core/notification_list.html",
        {
            "notifications": qs,
            "current_type": notif_type,
            "current_dist": dist_id,
            "type_choices": Notification.Type.choices,
            "distributors": Distributor.objects.order_by("name"),
        },
    )


@require_POST
def notification_mark_seen(request):
    """Mark all unseen notifications as seen."""
    updated = Notification.objects.filter(
        status=Notification.Status.UNSEEN
    ).update(status=Notification.Status.SEEN)
    messages.success(request, f"تم تعليم {updated} إشعار كمقروء.")
    return redirect("core:notification_list")
