"""
Generates system notifications for low stock, stale factories, and late
customer payments.

Thread-safe: each call uses its own DB connection via Django's ORM.
"""

import logging
from datetime import date, timedelta

from django.db import transaction
from django.db.models import F

from core.models import (
    CustomerDistributorAccount,
    Factory,
    Notification,
    Product,
)

logger = logging.getLogger(__name__)


def generate_all_notifications():
    """Master function that runs all notification checks."""
    _check_stale_factories()
    _check_late_customer_payments()
    _check_low_stock()


# ------------------------------------------------------------------
# Internal helpers
# ------------------------------------------------------------------


def _check_stale_factories():
    """Creates 'stale_factory' notification for factories with no purchase in > 7 days."""
    one_week_ago = date.today() - timedelta(days=7)

    stale_factories = Factory.objects.filter(
        last_purchase_date__lt=one_week_ago
    ).values_list("pk", "name")

    today_str = date.today().strftime("%Y-%m-%d %H:%M")

    for factory_id, name in stale_factories:
        already_exists = Notification.objects.filter(
            type=Notification.Type.STALE_FACTORY,
            reference_id=factory_id,
            status=Notification.Status.UNSEEN,
        ).exists()

        if not already_exists:
            message = f"لم تتم أي عملية شراء من مصنع '{name}' منذ أكثر من أسبوع."
            Notification.objects.create(
                date=date.today(),
                message=message,
                type=Notification.Type.STALE_FACTORY,
                reference_id=factory_id,
            )


def _check_late_customer_payments():
    """Creates / updates 'late_payment' notifications for overdue accounts."""
    accounts = (
        CustomerDistributorAccount.objects.filter(
            current_balance__gt=0,
            last_payment_date__isnull=False,
        )
        .select_related("customer", "distributor")
    )

    for acct in accounts:
        weeks_late = (date.today() - acct.last_payment_date).days // 7
        if weeks_late <= 0:
            continue

        customer_name = acct.customer.name
        dist_name = acct.distributor.name
        message = (
            f"العميل '{customer_name}' (موزع: {dist_name}) "
            f"لم يدفع منذ {weeks_late} أسابيع."
        )

        existing = Notification.objects.filter(
            type=Notification.Type.LATE_PAYMENT,
            reference_id=acct.pk,
            status=Notification.Status.UNSEEN,
        ).first()

        if existing:
            existing.message = message
            existing.save(update_fields=["message"])
        else:
            # Check if last notification already says the same week count
            last_msg = (
                Notification.objects.filter(
                    type=Notification.Type.LATE_PAYMENT,
                    reference_id=acct.pk,
                )
                .order_by("-pk")
                .values_list("message", flat=True)
                .first()
            )
            if not last_msg or f"منذ {weeks_late} أسابيع" not in last_msg:
                Notification.objects.create(
                    date=date.today(),
                    message=message,
                    type=Notification.Type.LATE_PAYMENT,
                    reference_id=acct.pk,
                )


def _check_low_stock():
    """Creates 'low_stock' notification for products below threshold."""
    low_products = Product.objects.filter(
        available_quantity__lt=F("low_stock_threshold")
    ).values_list("pk", "name", "available_quantity")

    for product_id, name, qty in low_products:
        already_exists = Notification.objects.filter(
            type=Notification.Type.LOW_STOCK,
            reference_id=product_id,
            status=Notification.Status.UNSEEN,
        ).exists()

        if not already_exists:
            message = f"تنبيه نقص مخزون: الصنف '{name}' لديه {qty} قطعة متبقية فقط."
            Notification.objects.create(
                date=date.today(),
                message=message,
                type=Notification.Type.LOW_STOCK,
                reference_id=product_id,
            )
