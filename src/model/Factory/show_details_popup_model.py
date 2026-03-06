from logger import get_logger
from model.utils.balance_cascade import cascade_factory_balances
from model.utils.wac_recalculator import recalculate_product_wac_and_quantity
from model.utils.edit_logger import log_edits

logger = get_logger(__name__)


class ShowDetailsPopupModel:
    def __init__(self, operation_id, db_conn):
        self.operation_id = operation_id
        self.conn = db_conn
        self.cursor = self.conn.cursor()

    # =================================================================
    # READ helpers (unchanged)
    # =================================================================

    def get_buy_details(self):
        self.cursor.execute(
            """Select
                P.name as product_code,
                FPI.price_per_item ,
                FPI.quantity ,
                FPI.discount_per_item ,
                FPI.quantity * (FPI.price_per_item  - FPI.discount_per_item) as total_price,
                CASE
                    WHEN FP.is_paid  = 0 THEN 'لاء'
                    ELSE 'نعم'
                END AS paid
                FROM 
                    Factory_Purchases_Bill_Items AS FPI
                JOIN
                    Factory_Purchases_Bills AS FP
                    ON FPI.purchases_bill_id = FP.purchases_bill_id
                JOIN 
                    Product AS P
                    ON FPI.product_id = P.product_id
                WHERE 
                    FPI.purchases_bill_id  = ?;
                
                """,
            (self.operation_id,),
        )

        return self.cursor.fetchall()

    def get_pay_details(self):
        self.cursor.execute(
            "SELECT amount_paid, balance_before FROM Factory_Pays WHERE pay_id = ?",
            (self.operation_id,),
        )

        return self.cursor.fetchall()

    def get_return_details(self):
        self.cursor.execute(
            """Select
                        P.name as product_code,
                        FRI.quantity ,
                        FRI.price_at_return ,
                        FRI.quantity  * FRI.price_at_return as total_price,
                        FR.reason 
                    FROM 
                        Factory_Return_Items  AS FRI
                    Join 
                        Product AS P
                        ON FRI.product_id = P.product_id
                    Join 
                        Factory_Returns AS FR
                        ON FRI.return_id = FR.return_id
                    WHERE 
                        FRI.return_id  = ?;
                    
                    """,
            (self.operation_id,),
        )
        return self.cursor.fetchall()

    # =================================================================
    # FULL-READ helpers (for pre-filling edit forms)
    # =================================================================

    def get_full_purchase_bill(self):
        """Returns the complete purchase bill header + items for editing."""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT purchases_bill_id, date, total_amount, is_paid, factory_id "
            "FROM Factory_Purchases_Bills WHERE purchases_bill_id = ?",
            (self.operation_id,),
        )
        row = cursor.fetchone()
        if not row:
            return None
        header = {
            "purchases_bill_id": row[0],
            "date": row[1],
            "total_amount": row[2],
            "is_paid": row[3],
            "factory_id": row[4],
        }
        cursor.execute(
            "SELECT fpi.bill_item_id, fpi.product_id, p.name, fpi.quantity, "
            "fpi.price_per_item, fpi.discount_per_item "
            "FROM Factory_Purchases_Bill_Items fpi "
            "JOIN Product p ON fpi.product_id = p.product_id "
            "WHERE fpi.purchases_bill_id = ?",
            (self.operation_id,),
        )
        items = []
        for item_row in cursor.fetchall():
            items.append(
                {
                    "bill_item_id": item_row[0],
                    "product_id": item_row[1],
                    "product_name": item_row[2],
                    "quantity": item_row[3],
                    "price": item_row[4],
                    "discount": item_row[5],
                }
            )
        header["items"] = items
        return header

    def get_full_payment(self):
        """Returns the complete payment record for editing."""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT fp.pay_id, fp.amount_paid, fp.date, fp.factory_id, "
            "fp.wallet_id, w.name AS wallet_name "
            "FROM Factory_Pays fp "
            "JOIN Wallets w ON fp.wallet_id = w.wallet_id "
            "WHERE fp.pay_id = ?",
            (self.operation_id,),
        )
        row = cursor.fetchone()
        if not row:
            return None
        return {
            "pay_id": row[0],
            "amount_paid": row[1],
            "date": row[2],
            "factory_id": row[3],
            "wallet_id": row[4],
            "wallet_name": row[5],
        }

    def get_full_return(self):
        """Returns the complete return header + items for editing."""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT return_id, date, total_amount, factory_id, reason "
            "FROM Factory_Returns WHERE return_id = ?",
            (self.operation_id,),
        )
        row = cursor.fetchone()
        if not row:
            return None
        header = {
            "return_id": row[0],
            "date": row[1],
            "total_amount": row[2],
            "factory_id": row[3],
            "reason": row[4],
        }
        cursor.execute(
            "SELECT fri.return_item_id, fri.product_id, p.name, "
            "fri.quantity, fri.price_at_return "
            "FROM Factory_Return_Items fri "
            "JOIN Product p ON fri.product_id = p.product_id "
            "WHERE fri.return_id = ?",
            (self.operation_id,),
        )
        items = []
        for item_row in cursor.fetchall():
            items.append(
                {
                    "return_item_id": item_row[0],
                    "product_id": item_row[1],
                    "product_name": item_row[2],
                    "quantity": item_row[3],
                    "price_at_return": item_row[4],
                }
            )
        header["items"] = items
        return header

    # =================================================================
    # DELETE operations
    # =================================================================

    def delete_purchase_bill(self):
        """Deletes a factory purchase bill, cascades balances, and recalculates WAC."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("BEGIN TRANSACTION")

            # 1. Read bill header
            cursor.execute(
                "SELECT factory_id FROM Factory_Purchases_Bills "
                "WHERE purchases_bill_id = ?",
                (self.operation_id,),
            )
            result = cursor.fetchone()
            if not result:
                return False, "الفاتورة غير موجودة"
            factory_id = result[0]

            # 2. Collect affected products before CASCADE delete removes items
            cursor.execute(
                "SELECT DISTINCT product_id FROM Factory_Purchases_Bill_Items "
                "WHERE purchases_bill_id = ?",
                (self.operation_id,),
            )
            affected_product_ids = [row[0] for row in cursor.fetchall()]

            # 3. Delete bill (items removed via ON DELETE CASCADE)
            cursor.execute(
                "DELETE FROM Factory_Purchases_Bills WHERE purchases_bill_id = ?",
                (self.operation_id,),
            )

            # 4. Rebuild factory ledger
            cascade_factory_balances(cursor, factory_id)

            # 5. Rebuild WAC + available_quantity for every affected product
            for pid in affected_product_ids:
                recalculate_product_wac_and_quantity(cursor, pid)

            self.conn.commit()
            return True, "تم حذف الفاتورة بنجاح"

        except Exception as e:
            self.conn.rollback()
            logger.error(
                "Failed to delete purchase bill %s: %s",
                self.operation_id,
                e,
                exc_info=True,
            )
            return False, f"حدث خطأ أثناء الحذف: {e}"

    def delete_payment(self):
        """Deletes a factory payment, restores the wallet, and cascades balances."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("BEGIN TRANSACTION")

            cursor.execute(
                "SELECT factory_id, wallet_id, amount_paid "
                "FROM Factory_Pays WHERE pay_id = ?",
                (self.operation_id,),
            )
            result = cursor.fetchone()
            if not result:
                return False, "الدفعة غير موجودة"
            factory_id, wallet_id, amount_paid = result

            # Restore wallet (payment had deducted from wallet)
            cursor.execute(
                "UPDATE Wallets SET current_balance = round(current_balance + ?, 2) "
                "WHERE wallet_id = ?",
                (amount_paid, wallet_id),
            )

            cursor.execute(
                "DELETE FROM Factory_Pays WHERE pay_id = ?",
                (self.operation_id,),
            )

            cascade_factory_balances(cursor, factory_id)

            self.conn.commit()
            return True, "تم حذف الدفعة بنجاح"

        except Exception as e:
            self.conn.rollback()
            logger.error(
                "Failed to delete factory payment %s: %s",
                self.operation_id,
                e,
                exc_info=True,
            )
            return False, f"حدث خطأ أثناء الحذف: {e}"

    def delete_return(self):
        """Deletes a factory return, cascades balances, and recalculates product quantities."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("BEGIN TRANSACTION")

            cursor.execute(
                "SELECT factory_id FROM Factory_Returns WHERE return_id = ?",
                (self.operation_id,),
            )
            result = cursor.fetchone()
            if not result:
                return False, "المرتجع غير موجود"
            factory_id = result[0]

            cursor.execute(
                "SELECT DISTINCT product_id FROM Factory_Return_Items "
                "WHERE return_id = ?",
                (self.operation_id,),
            )
            affected_product_ids = [row[0] for row in cursor.fetchall()]

            cursor.execute(
                "DELETE FROM Factory_Returns WHERE return_id = ?",
                (self.operation_id,),
            )

            cascade_factory_balances(cursor, factory_id)

            for pid in affected_product_ids:
                recalculate_product_wac_and_quantity(cursor, pid)

            self.conn.commit()
            return True, "تم حذف المرتجع بنجاح"

        except Exception as e:
            self.conn.rollback()
            logger.error(
                "Failed to delete factory return %s: %s",
                self.operation_id,
                e,
                exc_info=True,
            )
            return False, f"حدث خطأ أثناء الحذف: {e}"

    # =================================================================
    # EDIT operations
    # =================================================================

    def edit_payment(self, new_amount, new_date):
        """Edits a factory payment amount and/or date.

        Steps:
            1. Reverse the old wallet deduction.
            2. Apply the new wallet deduction (validate balance).
            3. Update the payment record.
            4. Cascade factory balances.
            5. Log changes.

        Returns:
            (True, success_msg) or (False, error_msg)
        """
        cursor = self.conn.cursor()
        try:
            cursor.execute("BEGIN TRANSACTION")

            cursor.execute(
                "SELECT factory_id, wallet_id, amount_paid, date "
                "FROM Factory_Pays WHERE pay_id = ?",
                (self.operation_id,),
            )
            result = cursor.fetchone()
            if not result:
                return False, "الدفعة غير موجودة"
            factory_id, wallet_id, old_amount, old_date = result

            # Reverse the old wallet impact, then apply the new one
            wallet_delta = round(new_amount - old_amount, 2)
            if wallet_delta != 0:
                cursor.execute(
                    "SELECT current_balance FROM Wallets WHERE wallet_id = ?",
                    (wallet_id,),
                )
                wallet_balance = cursor.fetchone()[0]
                if wallet_balance < wallet_delta:
                    self.conn.rollback()
                    return False, "رصيد الخزنة غير كافٍ لإتمام التعديل."

                cursor.execute(
                    "UPDATE Wallets SET current_balance = round(current_balance - ?, 2) "
                    "WHERE wallet_id = ?",
                    (wallet_delta, wallet_id),
                )

            # Update the payment record
            cursor.execute(
                "UPDATE Factory_Pays SET amount_paid = ?, date = ? WHERE pay_id = ?",
                (new_amount, new_date, self.operation_id),
            )

            # Cascade all factory balances
            cascade_factory_balances(cursor, factory_id)

            # Audit log
            log_edits(
                cursor,
                "Factory_Pays",
                self.operation_id,
                [
                    ("amount_paid", old_amount, new_amount),
                    ("date", old_date, new_date),
                ],
            )

            self.conn.commit()
            return True, "تم تعديل الدفعة بنجاح"

        except Exception as e:
            self.conn.rollback()
            logger.error(
                "Failed to edit factory payment %s: %s",
                self.operation_id,
                e,
                exc_info=True,
            )
            return False, f"حدث خطأ أثناء التعديل: {e}"

    def edit_purchase_bill(self, updated_data):
        """Edits a factory purchase bill header and items.

        Args:
            updated_data: dict with keys:
                date, total_amount, is_paid,
                items: list of {product_id, product_name, quantity, price, discount}

        Returns:
            (True, success_msg) or (False, error_msg)
        """
        cursor = self.conn.cursor()
        try:
            cursor.execute("BEGIN TRANSACTION")

            # 1. Read current bill
            cursor.execute(
                "SELECT factory_id, date, total_amount, is_paid "
                "FROM Factory_Purchases_Bills WHERE purchases_bill_id = ?",
                (self.operation_id,),
            )
            result = cursor.fetchone()
            if not result:
                return False, "الفاتورة غير موجودة"
            factory_id, old_date, old_total, old_is_paid = result

            # 2. Collect old affected products
            cursor.execute(
                "SELECT DISTINCT product_id "
                "FROM Factory_Purchases_Bill_Items WHERE purchases_bill_id = ?",
                (self.operation_id,),
            )
            old_product_ids = {row[0] for row in cursor.fetchall()}

            # 3. Update bill header
            cursor.execute(
                "UPDATE Factory_Purchases_Bills "
                "SET date = ?, total_amount = ?, is_paid = ? "
                "WHERE purchases_bill_id = ?",
                (
                    updated_data["date"],
                    updated_data["total_amount"],
                    updated_data["is_paid"],
                    self.operation_id,
                ),
            )

            # 4. Delete old items (CASCADE would handle this on bill delete,
            #    but here we manually delete items then reinsert)
            cursor.execute(
                "DELETE FROM Factory_Purchases_Bill_Items WHERE purchases_bill_id = ?",
                (self.operation_id,),
            )

            # 5. Insert new items
            new_product_ids = set()
            for item in updated_data["items"]:
                cursor.execute(
                    "INSERT INTO Factory_Purchases_Bill_Items "
                    "(quantity, price_per_item, discount_per_item, purchases_bill_id, product_id) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        item["quantity"],
                        item["price"],
                        item["discount"],
                        self.operation_id,
                        item["product_id"],
                    ),
                )
                new_product_ids.add(item["product_id"])

            # 6. Cascade factory balances
            cascade_factory_balances(cursor, factory_id)

            # 7. Recalculate WAC for all affected products (old + new)
            all_affected = old_product_ids | new_product_ids
            for pid in all_affected:
                recalculate_product_wac_and_quantity(cursor, pid)

            # 8. Validate no product has negative available_quantity
            for pid in all_affected:
                cursor.execute(
                    "SELECT available_quantity, name FROM Product WHERE product_id = ?",
                    (pid,),
                )
                qty, name = cursor.fetchone()
                if qty < 0:
                    self.conn.rollback()
                    return False, (
                        f"لا يمكن حفظ التعديل: المخزون المتاح للصنف '{name}' "
                        f"سيصبح سالباً ({qty})."
                    )

            # 9. Audit log
            log_edits(
                cursor,
                "Factory_Purchases_Bills",
                self.operation_id,
                [
                    ("date", old_date, updated_data["date"]),
                    ("total_amount", old_total, updated_data["total_amount"]),
                    ("is_paid", old_is_paid, updated_data["is_paid"]),
                ],
            )

            self.conn.commit()
            return True, "تم تعديل الفاتورة بنجاح"

        except Exception as e:
            self.conn.rollback()
            logger.error(
                "Failed to edit purchase bill %s: %s",
                self.operation_id,
                e,
                exc_info=True,
            )
            return False, f"حدث خطأ أثناء التعديل: {e}"

    def edit_return(self, updated_data):
        """Edits a factory return header and items.

        Args:
            updated_data: dict with keys:
                date, total_amount, reason,
                items: list of {product_id, quantity, price_at_return}

        Returns:
            (True, success_msg) or (False, error_msg)
        """
        cursor = self.conn.cursor()
        try:
            cursor.execute("BEGIN TRANSACTION")

            cursor.execute(
                "SELECT factory_id, date, total_amount, reason "
                "FROM Factory_Returns WHERE return_id = ?",
                (self.operation_id,),
            )
            result = cursor.fetchone()
            if not result:
                return False, "المرتجع غير موجود"
            factory_id, old_date, old_total, old_reason = result

            # Collect old affected products
            cursor.execute(
                "SELECT DISTINCT product_id FROM Factory_Return_Items WHERE return_id = ?",
                (self.operation_id,),
            )
            old_product_ids = {row[0] for row in cursor.fetchall()}

            # Update header
            cursor.execute(
                "UPDATE Factory_Returns SET date = ?, total_amount = ?, reason = ? "
                "WHERE return_id = ?",
                (
                    updated_data["date"],
                    updated_data["total_amount"],
                    updated_data["reason"],
                    self.operation_id,
                ),
            )

            # Delete old items, insert new
            cursor.execute(
                "DELETE FROM Factory_Return_Items WHERE return_id = ?",
                (self.operation_id,),
            )
            new_product_ids = set()
            for item in updated_data["items"]:
                cursor.execute(
                    "INSERT INTO Factory_Return_Items "
                    "(quantity, price_at_return, return_id, product_id) "
                    "VALUES (?, ?, ?, ?)",
                    (
                        item["quantity"],
                        item["price_at_return"],
                        self.operation_id,
                        item["product_id"],
                    ),
                )
                new_product_ids.add(item["product_id"])

            # Cascade & recalculate
            cascade_factory_balances(cursor, factory_id)
            all_affected = old_product_ids | new_product_ids
            for pid in all_affected:
                recalculate_product_wac_and_quantity(cursor, pid)

            # Validate no negative stock
            for pid in all_affected:
                cursor.execute(
                    "SELECT available_quantity, name FROM Product WHERE product_id = ?",
                    (pid,),
                )
                qty, name = cursor.fetchone()
                if qty < 0:
                    self.conn.rollback()
                    return False, (
                        f"لا يمكن حفظ التعديل: المخزون المتاح للصنف '{name}' "
                        f"سيصبح سالباً ({qty})."
                    )

            # Audit log
            log_edits(
                cursor,
                "Factory_Returns",
                self.operation_id,
                [
                    ("date", old_date, updated_data["date"]),
                    ("total_amount", old_total, updated_data["total_amount"]),
                    ("reason", old_reason, updated_data["reason"]),
                ],
            )

            self.conn.commit()
            return True, "تم تعديل المرتجع بنجاح"

        except Exception as e:
            self.conn.rollback()
            logger.error(
                "Failed to edit factory return %s: %s",
                self.operation_id,
                e,
                exc_info=True,
            )
            return False, f"حدث خطأ أثناء التعديل: {e}"
