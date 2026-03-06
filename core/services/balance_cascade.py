"""
Recalculates balance_before / balance_after ledger snapshots for every
transaction belonging to a factory or customer-distributor account.

Call after any insert / update / delete on a transaction table.
Must be invoked inside ``transaction.atomic()``.
"""

import logging

from django.db import transaction
from django.db.models import Sum

from core.models import (
    CustomerDistributorAccount,
    CustomerPay,
    CustomerReturn,
    CustomerReturnItem,
    CustomerSalesBill,
    CustomerSalesBillItem,
    Factory,
    FactoryPay,
    FactoryPurchaseBill,
    FactoryPurchaseBillItem,
    FactoryReturn,
    FactoryReturnItem,
)

logger = logging.getLogger(__name__)

_FACTORY_TYPE_ORDER = {"purchase": 0, "payment": 1, "return": 2}
_CUSTOMER_TYPE_ORDER = {"sale": 0, "payment": 1, "return": 2}


# ======================================================================
# Factory
# ======================================================================


def cascade_factory_balances(factory_id):
    """
    Replays every transaction for *factory_id* in chronological order and
    rewrites every ``balance_before`` / ``balance_after`` value so the
    ledger is self-consistent.  Also refreshes ``Factory.current_balance``,
    ``current_quantity`` and ``last_purchase_date``.

    Must be called inside ``transaction.atomic()``.

    Returns:
        ``(final_balance, final_quantity)``
    """
    all_txns = []

    # --- Purchases ---
    for bill in FactoryPurchaseBill.objects.filter(factory_id=factory_id):
        qty = (
            FactoryPurchaseBillItem.objects.filter(bill=bill)
            .aggregate(total=Sum("quantity"))["total"]
            or 0
        )
        all_txns.append(
            {
                "obj": bill,
                "date": str(bill.date),
                "amount": float(bill.total_amount),
                "is_paid": bill.is_paid,
                "type": "purchase",
                "quantity": qty,
            }
        )

    # --- Payments ---
    for pay in FactoryPay.objects.filter(factory_id=factory_id):
        all_txns.append(
            {
                "obj": pay,
                "date": str(pay.date),
                "amount": float(pay.amount_paid),
                "type": "payment",
                "quantity": 0,
            }
        )

    # --- Returns ---
    for ret in FactoryReturn.objects.filter(factory_id=factory_id):
        qty = (
            FactoryReturnItem.objects.filter(factory_return=ret)
            .aggregate(total=Sum("quantity"))["total"]
            or 0
        )
        all_txns.append(
            {
                "obj": ret,
                "date": str(ret.date),
                "amount": float(ret.total_amount),
                "type": "return",
                "quantity": qty,
            }
        )

    # Deterministic chronological sort
    all_txns.sort(
        key=lambda t: (t["date"], _FACTORY_TYPE_ORDER[t["type"]], t["obj"].pk)
    )

    running_balance = 0.0
    running_quantity = 0

    for txn in all_txns:
        balance_before = round(running_balance, 2)

        if txn["type"] == "purchase":
            if not txn.get("is_paid", False):
                running_balance += txn["amount"]
            running_quantity += txn["quantity"]
        elif txn["type"] == "payment":
            running_balance -= txn["amount"]
        elif txn["type"] == "return":
            running_balance -= txn["amount"]
            running_quantity -= txn["quantity"]

        balance_after = round(running_balance, 2)

        obj = txn["obj"]
        obj.balance_before = balance_before
        obj.balance_after = balance_after
        obj.save(update_fields=["balance_before", "balance_after"])

    final_balance = round(running_balance, 2)
    final_quantity = running_quantity

    # Refresh last_purchase_date
    last_purchase_date = (
        FactoryPurchaseBill.objects.filter(factory_id=factory_id)
        .order_by("-date")
        .values_list("date", flat=True)
        .first()
    )

    Factory.objects.filter(pk=factory_id).update(
        current_balance=final_balance,
        current_quantity=final_quantity,
        last_purchase_date=last_purchase_date,
    )

    logger.info(
        "Cascaded factory %s balances: balance=%.2f  qty=%d  last_purchase=%s",
        factory_id,
        final_balance,
        final_quantity,
        last_purchase_date,
    )
    return final_balance, final_quantity


# ======================================================================
# Customer (per distributor account)
# ======================================================================


def cascade_customer_balances(customer_id, distributor_id):
    """
    Replays every transaction for a *customer + distributor* pair and
    rewrites balance snapshots.  Also refreshes
    ``CustomerDistributorAccount.current_balance``, ``current_quantity``
    and ``last_payment_date``.

    Must be called inside ``transaction.atomic()``.

    Returns:
        ``(final_balance, final_quantity)``
    """
    all_txns = []
    filters = {"customer_id": customer_id, "distributor_id": distributor_id}

    # --- Sales ---
    for bill in CustomerSalesBill.objects.filter(**filters):
        qty = (
            CustomerSalesBillItem.objects.filter(bill=bill)
            .aggregate(total=Sum("quantity"))["total"]
            or 0
        )
        all_txns.append(
            {
                "obj": bill,
                "date": str(bill.date),
                "amount": float(bill.total_amount),
                "is_paid": bill.is_paid,
                "type": "sale",
                "quantity": qty,
            }
        )

    # --- Payments ---
    for pay in CustomerPay.objects.filter(**filters):
        all_txns.append(
            {
                "obj": pay,
                "date": str(pay.date),
                "amount": float(pay.amount_paid),
                "type": "payment",
                "quantity": 0,
            }
        )

    # --- Returns ---
    for ret in CustomerReturn.objects.filter(**filters):
        qty = (
            CustomerReturnItem.objects.filter(customer_return=ret)
            .aggregate(total=Sum("quantity"))["total"]
            or 0
        )
        all_txns.append(
            {
                "obj": ret,
                "date": str(ret.date),
                "amount": float(ret.total_amount),
                "type": "return",
                "quantity": qty,
            }
        )

    # Deterministic chronological sort
    all_txns.sort(
        key=lambda t: (t["date"], _CUSTOMER_TYPE_ORDER[t["type"]], t["obj"].pk)
    )

    running_balance = 0.0
    running_quantity = 0

    for txn in all_txns:
        balance_before = round(running_balance, 2)

        if txn["type"] == "sale":
            if not txn.get("is_paid", False):
                running_balance += txn["amount"]
            running_quantity += txn["quantity"]
        elif txn["type"] == "payment":
            running_balance -= txn["amount"]
        elif txn["type"] == "return":
            running_balance -= txn["amount"]
            running_quantity -= txn["quantity"]

        balance_after = round(running_balance, 2)

        obj = txn["obj"]
        obj.balance_before = balance_before
        obj.balance_after = balance_after
        obj.save(update_fields=["balance_before", "balance_after"])

    final_balance = round(running_balance, 2)
    final_quantity = running_quantity

    # Refresh last_payment_date
    last_payment_date = (
        CustomerPay.objects.filter(**filters)
        .order_by("-date")
        .values_list("date", flat=True)
        .first()
    )

    CustomerDistributorAccount.objects.filter(
        customer_id=customer_id, distributor_id=distributor_id
    ).update(
        current_balance=final_balance,
        current_quantity=final_quantity,
        last_payment_date=last_payment_date,
    )

    logger.info(
        "Cascaded customer %s / distributor %s balances: "
        "balance=%.2f  qty=%d  last_payment=%s",
        customer_id,
        distributor_id,
        final_balance,
        final_quantity,
        last_payment_date,
    )
    return final_balance, final_quantity
