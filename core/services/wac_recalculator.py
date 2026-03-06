"""
Replays all inventory events for a product in chronological order to
recompute ``weighted_average_cost`` and ``available_quantity``.

Call after any insert / update / delete that affects a product's stock
and BEFORE commit.
"""

import logging

from core.models import (
    CustomerReturnItem,
    CustomerSalesBillItem,
    FactoryPurchaseBillItem,
    FactoryReturnItem,
    Product,
)

logger = logging.getLogger(__name__)


def recalculate_product_wac_and_quantity(product_id):
    """
    Replays all inventory events for *product_id* in chronological order
    to recompute ``weighted_average_cost`` and ``available_quantity``.

    Events considered:

    ===============  ================  ============
    Event            Quantity effect    WAC effect
    ===============  ================  ============
    Purchase         +qty              recalculated
    Factory return   −qty              unchanged
    Customer sale    −qty              unchanged
    Customer return  +qty              unchanged
    ===============  ================  ============

    Must be called inside ``transaction.atomic()``.

    Returns:
        ``(final_wac, final_quantity)``
    """
    events = []

    # --- Factory purchases (add qty, update WAC) ---
    for item in FactoryPurchaseBillItem.objects.filter(
        product_id=product_id
    ).select_related("bill"):
        events.append(
            {
                "type": "purchase",
                "qty": item.quantity,
                "price": float(item.price_per_item),
                "discount": float(item.discount_per_item),
                "date": str(item.bill.date),
                "id": item.bill.pk,
                "type_order": 0,
            }
        )

    # --- Factory returns (subtract qty) ---
    for item in FactoryReturnItem.objects.filter(
        product_id=product_id
    ).select_related("factory_return"):
        events.append(
            {
                "type": "factory_return",
                "qty": item.quantity,
                "date": str(item.factory_return.date),
                "id": item.factory_return.pk,
                "type_order": 1,
            }
        )

    # --- Customer sales (subtract qty) ---
    for item in CustomerSalesBillItem.objects.filter(
        product_id=product_id
    ).select_related("bill"):
        events.append(
            {
                "type": "customer_sale",
                "qty": item.quantity,
                "date": str(item.bill.date),
                "id": item.bill.pk,
                "type_order": 2,
            }
        )

    # --- Customer returns (add qty back) ---
    for item in CustomerReturnItem.objects.filter(
        product_id=product_id
    ).select_related("customer_return"):
        events.append(
            {
                "type": "customer_return",
                "qty": item.quantity,
                "date": str(item.customer_return.date),
                "id": item.customer_return.pk,
                "type_order": 3,
            }
        )

    # Chronological sort
    events.sort(key=lambda e: (e["date"], e["type_order"], e["id"]))

    running_qty = 0
    running_wac = 0.0

    for event in events:
        if event["type"] == "purchase":
            net_price = event["price"] - event["discount"]
            new_qty = event["qty"]
            total_qty = running_qty + new_qty
            if total_qty > 0:
                running_wac = round(
                    ((running_qty * running_wac) + (new_qty * net_price)) / total_qty,
                    2,
                )
            else:
                running_wac = round(net_price, 2)
            running_qty = total_qty
        elif event["type"] in ("factory_return", "customer_sale"):
            running_qty -= event["qty"]
        elif event["type"] == "customer_return":
            running_qty += event["qty"]

    # Persist
    Product.objects.filter(pk=product_id).update(
        weighted_average_cost=running_wac,
        available_quantity=running_qty,
    )

    logger.info(
        "Recalculated product %s: WAC=%.2f  available_quantity=%d",
        product_id,
        running_wac,
        running_qty,
    )
    return running_wac, running_qty
