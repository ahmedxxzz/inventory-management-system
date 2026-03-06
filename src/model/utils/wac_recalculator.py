"""
Shared utility for recalculating a product's Weighted Average Cost (WAC)
and available_quantity by replaying every inventory event from scratch.

Call after any insert / update / delete that affects a product's quantity
and BEFORE commit.
"""

from logger import get_logger

logger = get_logger(__name__)


def recalculate_product_wac_and_quantity(cursor, product_id):
    """
    Replays all inventory events for *product_id* in chronological order
    to recompute ``weighted_average_cost`` and ``available_quantity``.

    Events considered:

    =========== =============== ================
    Event       Quantity effect  WAC effect
    =========== =============== ================
    Purchase    +qty            recalculated
    Fac. return −qty            unchanged
    Cust. sale  −qty            unchanged
    Cust. return+qty            unchanged
    =========== =============== ================

    Args:
        cursor: An active ``sqlite3.Cursor`` (within a transaction).
        product_id: PK of the product to recalculate.

    Returns:
        ``(final_wac, final_quantity)``
    """
    events = []

    # --- Factory purchases (add qty, update WAC) ---
    cursor.execute(
        """
        SELECT fpbi.quantity, fpbi.price_per_item, fpbi.discount_per_item,
               fpb.date, fpb.purchases_bill_id
        FROM Factory_Purchases_Bill_Items fpbi
        JOIN Factory_Purchases_Bills fpb
             ON fpbi.purchases_bill_id = fpb.purchases_bill_id
        WHERE fpbi.product_id = ?
    """,
        (product_id,),
    )
    for qty, price, discount, dt, bid in cursor.fetchall():
        events.append(
            {
                "type": "purchase",
                "qty": qty,
                "price": price,
                "discount": discount,
                "date": dt,
                "id": bid,
                "type_order": 0,
            }
        )

    # --- Factory returns (subtract qty) ---
    cursor.execute(
        """
        SELECT fri.quantity, fr.date, fr.return_id
        FROM Factory_Return_Items fri
        JOIN Factory_Returns fr ON fri.return_id = fr.return_id
        WHERE fri.product_id = ?
    """,
        (product_id,),
    )
    for qty, dt, rid in cursor.fetchall():
        events.append(
            {
                "type": "factory_return",
                "qty": qty,
                "date": dt,
                "id": rid,
                "type_order": 1,
            }
        )

    # --- Customer sales (subtract qty) ---
    cursor.execute(
        """
        SELECT csbi.quantity, csb.date, csb.sales_bill_id
        FROM Customer_Sales_Bill_Items csbi
        JOIN Customer_Sales_Bills csb
             ON csbi.sales_bill_id = csb.sales_bill_id
        WHERE csbi.product_id = ?
    """,
        (product_id,),
    )
    for qty, dt, sid in cursor.fetchall():
        events.append(
            {
                "type": "customer_sale",
                "qty": qty,
                "date": dt,
                "id": sid,
                "type_order": 2,
            }
        )

    # --- Customer returns (add qty back) ---
    cursor.execute(
        """
        SELECT cri.quantity, cr.date, cr.return_id
        FROM Customer_Return_Items cri
        JOIN Customer_Returns cr ON cri.return_id = cr.return_id
        WHERE cri.product_id = ?
    """,
        (product_id,),
    )
    for qty, dt, rid in cursor.fetchall():
        events.append(
            {
                "type": "customer_return",
                "qty": qty,
                "date": dt,
                "id": rid,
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
    cursor.execute(
        "UPDATE Product "
        "SET weighted_average_cost = ?, available_quantity = ? "
        "WHERE product_id = ?",
        (running_wac, running_qty, product_id),
    )

    logger.info(
        "Recalculated product %s: WAC=%.2f  available_quantity=%d",
        product_id,
        running_wac,
        running_qty,
    )
    return running_wac, running_qty
