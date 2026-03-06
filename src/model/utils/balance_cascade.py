"""
Shared utility for recalculating balance_before / balance_after snapshots
across all transactions for a given factory or customer account.

Call after any insert / update / delete on a transaction table and BEFORE commit.
"""

from logger import get_logger

logger = get_logger(__name__)

# Deterministic ordering when multiple transaction types share the same date.
_FACTORY_TYPE_ORDER = {"purchase": 0, "payment": 1, "return": 2}
_CUSTOMER_TYPE_ORDER = {"sale": 0, "payment": 1, "return": 2}


# ======================================================================
# Factory
# ======================================================================


def cascade_factory_balances(cursor, factory_id):
    """
    Replays every transaction for *factory_id* in chronological order and
    rewrites every ``balance_before`` / ``balance_after`` value so the ledger
    is self‑consistent.  Also refreshes ``Factories.current_balance``,
    ``current_quantity`` and ``last_purchase_date``.

    Args:
        cursor: An active ``sqlite3.Cursor`` inside a transaction.
        factory_id: PK of the factory to cascade.

    Returns:
        ``(final_balance, final_quantity)`` after the replay.
    """
    all_txns = []

    # --- Purchases ---
    cursor.execute(
        "SELECT purchases_bill_id, date, total_amount, is_paid "
        "FROM Factory_Purchases_Bills WHERE factory_id = ?",
        (factory_id,),
    )
    for bid, dt, amt, paid in cursor.fetchall():
        cursor.execute(
            "SELECT COALESCE(SUM(quantity), 0) "
            "FROM Factory_Purchases_Bill_Items WHERE purchases_bill_id = ?",
            (bid,),
        )
        qty = cursor.fetchone()[0]
        all_txns.append(
            {
                "table": "Factory_Purchases_Bills",
                "id_col": "purchases_bill_id",
                "id": bid,
                "date": dt,
                "amount": amt,
                "is_paid": paid,
                "type": "purchase",
                "quantity": qty,
            }
        )

    # --- Payments ---
    cursor.execute(
        "SELECT pay_id, date, amount_paid " "FROM Factory_Pays WHERE factory_id = ?",
        (factory_id,),
    )
    for pid, dt, amt in cursor.fetchall():
        all_txns.append(
            {
                "table": "Factory_Pays",
                "id_col": "pay_id",
                "id": pid,
                "date": dt,
                "amount": amt,
                "type": "payment",
                "quantity": 0,
            }
        )

    # --- Returns ---
    cursor.execute(
        "SELECT return_id, date, total_amount "
        "FROM Factory_Returns WHERE factory_id = ?",
        (factory_id,),
    )
    for rid, dt, amt in cursor.fetchall():
        cursor.execute(
            "SELECT COALESCE(SUM(quantity), 0) "
            "FROM Factory_Return_Items WHERE return_id = ?",
            (rid,),
        )
        qty = cursor.fetchone()[0]
        all_txns.append(
            {
                "table": "Factory_Returns",
                "id_col": "return_id",
                "id": rid,
                "date": dt,
                "amount": amt,
                "type": "return",
                "quantity": qty,
            }
        )

    # Deterministic chronological sort
    all_txns.sort(key=lambda t: (t["date"], _FACTORY_TYPE_ORDER[t["type"]], t["id"]))

    running_balance = 0.0
    running_quantity = 0

    for txn in all_txns:
        balance_before = round(running_balance, 2)

        if txn["type"] == "purchase":
            if txn.get("is_paid", 0) == 0:  # credit purchase
                running_balance += txn["amount"]
            running_quantity += txn["quantity"]
        elif txn["type"] == "payment":
            running_balance -= txn["amount"]
        elif txn["type"] == "return":
            running_balance -= txn["amount"]
            running_quantity -= txn["quantity"]

        balance_after = round(running_balance, 2)

        cursor.execute(
            f"UPDATE {txn['table']} "
            f"SET balance_before = ?, balance_after = ? "
            f"WHERE {txn['id_col']} = ?",
            (balance_before, balance_after, txn["id"]),
        )

    final_balance = round(running_balance, 2)
    final_quantity = running_quantity

    # Refresh last_purchase_date
    cursor.execute(
        "SELECT MAX(date) FROM Factory_Purchases_Bills WHERE factory_id = ?",
        (factory_id,),
    )
    last_purchase_date = cursor.fetchone()[0]  # None when no purchases remain

    cursor.execute(
        "UPDATE Factories "
        "SET current_balance = ?, current_quantity = ?, last_purchase_date = ? "
        "WHERE factory_id = ?",
        (final_balance, final_quantity, last_purchase_date, factory_id),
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


def cascade_customer_balances(cursor, customer_id, distributor_id):
    """
    Replays every transaction for a *customer + distributor* pair and
    rewrites balance snapshots.  Also refreshes
    ``Customer_Distributor_Accounts.current_balance``, ``current_quantity``
    and ``last_payment_date``.

    Args:
        cursor: An active ``sqlite3.Cursor`` inside a transaction.
        customer_id: PK of the customer.
        distributor_id: PK of the distributor.

    Returns:
        ``(final_balance, final_quantity)`` after the replay.
    """
    all_txns = []
    params = (customer_id, distributor_id)

    # --- Sales ---
    cursor.execute(
        "SELECT sales_bill_id, date, total_amount, is_paid "
        "FROM Customer_Sales_Bills WHERE customer_id = ? AND distributor_id = ?",
        params,
    )
    for sid, dt, amt, paid in cursor.fetchall():
        cursor.execute(
            "SELECT COALESCE(SUM(quantity), 0) "
            "FROM Customer_Sales_Bill_Items WHERE sales_bill_id = ?",
            (sid,),
        )
        qty = cursor.fetchone()[0]
        all_txns.append(
            {
                "table": "Customer_Sales_Bills",
                "id_col": "sales_bill_id",
                "id": sid,
                "date": dt,
                "amount": amt,
                "is_paid": paid,
                "type": "sale",
                "quantity": qty,
            }
        )

    # --- Payments ---
    cursor.execute(
        "SELECT pay_id, date, amount_paid "
        "FROM Customer_Pays WHERE customer_id = ? AND distributor_id = ?",
        params,
    )
    for pid, dt, amt in cursor.fetchall():
        all_txns.append(
            {
                "table": "Customer_Pays",
                "id_col": "pay_id",
                "id": pid,
                "date": dt,
                "amount": amt,
                "type": "payment",
                "quantity": 0,
            }
        )

    # --- Returns ---
    cursor.execute(
        "SELECT return_id, date, total_amount "
        "FROM Customer_Returns WHERE customer_id = ? AND distributor_id = ?",
        params,
    )
    for rid, dt, amt in cursor.fetchall():
        cursor.execute(
            "SELECT COALESCE(SUM(quantity), 0) "
            "FROM Customer_Return_Items WHERE return_id = ?",
            (rid,),
        )
        qty = cursor.fetchone()[0]
        all_txns.append(
            {
                "table": "Customer_Returns",
                "id_col": "return_id",
                "id": rid,
                "date": dt,
                "amount": amt,
                "type": "return",
                "quantity": qty,
            }
        )

    all_txns.sort(key=lambda t: (t["date"], _CUSTOMER_TYPE_ORDER[t["type"]], t["id"]))

    running_balance = 0.0
    running_quantity = 0

    for txn in all_txns:
        balance_before = round(running_balance, 2)

        if txn["type"] == "sale":
            if txn.get("is_paid", 0) == 0:  # credit sale
                running_balance += txn["amount"]
            running_quantity += txn["quantity"]
        elif txn["type"] == "payment":
            running_balance -= txn["amount"]
        elif txn["type"] == "return":
            running_balance -= txn["amount"]
            running_quantity -= txn["quantity"]

        balance_after = round(running_balance, 2)

        cursor.execute(
            f"UPDATE {txn['table']} "
            f"SET balance_before = ?, balance_after = ? "
            f"WHERE {txn['id_col']} = ?",
            (balance_before, balance_after, txn["id"]),
        )

    final_balance = round(running_balance, 2)
    final_quantity = running_quantity

    # Refresh last_payment_date
    cursor.execute(
        "SELECT MAX(date) FROM Customer_Pays "
        "WHERE customer_id = ? AND distributor_id = ?",
        params,
    )
    last_payment_date = cursor.fetchone()[0]

    cursor.execute(
        "UPDATE Customer_Distributor_Accounts "
        "SET current_balance = ?, current_quantity = ?, last_payment_date = ? "
        "WHERE customer_id = ? AND distributor_id = ?",
        (final_balance, final_quantity, last_payment_date, customer_id, distributor_id),
    )

    logger.info(
        "Cascaded customer %s / distributor %s balances: balance=%.2f  qty=%d  last_payment=%s",
        customer_id,
        distributor_id,
        final_balance,
        final_quantity,
        last_payment_date,
    )
    return final_balance, final_quantity
