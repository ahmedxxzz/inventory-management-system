from logger import get_logger
from model.utils.balance_cascade import cascade_customer_balances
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
                CSI.price_per_item ,
                CSI.quantity ,
                CSI.discount_per_item ,
                CSI.quantity * (CSI.price_per_item  - CSI.discount_per_item) as total_price,
                CASE
                    WHEN CS.is_paid  = 0 THEN 'لاء'
                    ELSE 'نعم'
                END AS paid
                FROM 
                    Customer_Sales_Bill_Items AS CSI
                JOIN
                    Customer_Sales_Bills AS CS
                    ON CSI.sales_bill_id = CS.sales_bill_id
                JOIN 
                    Product AS P
                    ON CSI.product_id = P.product_id
                WHERE 
                    CS.sales_bill_id= ?;
                
                """,
            (self.operation_id,),
        )

        return self.cursor.fetchall()

    def get_pay_details(self):
        self.cursor.execute(
            "SELECT amount_paid, balance_before FROM Customer_Pays WHERE pay_id = ?",
            (self.operation_id,),
        )

        return self.cursor.fetchall()

    def get_return_details(self):
        self.cursor.execute(
            """Select
                        P.name as product_code,
                        CRI.quantity ,
                        CRI.price_at_return ,
                        CRI.quantity  * CRI.price_at_return as total_price,
                        CR.reason
                    FROM 
                        Customer_Return_Items  AS CRI
                    Join 
                        Product AS P
                        ON CRI.product_id = P.product_id
                    Join
                        Customer_Returns AS CR
                        ON CRI.return_id = CR.return_id
                    WHERE 
                        CR.return_id  = ?;
                    
                    """,
            (self.operation_id,),
        )
        return self.cursor.fetchall()

    # =================================================================
    # FULL-READ helpers (for pre-filling edit forms)
    # =================================================================

    def get_full_sales_bill(self):
        """Returns the complete sales bill header + items for editing."""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT sales_bill_id, date, total_amount, is_paid, customer_id, distributor_id "
            "FROM Customer_Sales_Bills WHERE sales_bill_id = ?",
            (self.operation_id,),
        )
        row = cursor.fetchone()
        if not row:
            return None
        header = {
            "sales_bill_id": row[0],
            "date": row[1],
            "total_amount": row[2],
            "is_paid": row[3],
            "customer_id": row[4],
            "distributor_id": row[5],
        }
        cursor.execute(
            "SELECT csbi.bill_item_id, csbi.product_id, p.name, csbi.quantity, "
            "csbi.price_per_item, csbi.discount_per_item "
            "FROM Customer_Sales_Bill_Items csbi "
            "JOIN Product p ON csbi.product_id = p.product_id "
            "WHERE csbi.sales_bill_id = ?",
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
        """Returns the complete customer payment record for editing."""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT cp.pay_id, cp.amount_paid, cp.date, cp.customer_id, "
            "cp.distributor_id, cp.wallet_id, w.name AS wallet_name "
            "FROM Customer_Pays cp "
            "JOIN Wallets w ON cp.wallet_id = w.wallet_id "
            "WHERE cp.pay_id = ?",
            (self.operation_id,),
        )
        row = cursor.fetchone()
        if not row:
            return None
        return {
            "pay_id": row[0],
            "amount_paid": row[1],
            "date": row[2],
            "customer_id": row[3],
            "distributor_id": row[4],
            "wallet_id": row[5],
            "wallet_name": row[6],
        }

    def get_full_return(self):
        """Returns the complete customer return header + items for editing."""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT return_id, date, total_amount, customer_id, distributor_id, reason "
            "FROM Customer_Returns WHERE return_id = ?",
            (self.operation_id,),
        )
        row = cursor.fetchone()
        if not row:
            return None
        header = {
            "return_id": row[0],
            "date": row[1],
            "total_amount": row[2],
            "customer_id": row[3],
            "distributor_id": row[4],
            "reason": row[5],
        }
        cursor.execute(
            "SELECT cri.return_item_id, cri.product_id, p.name, "
            "cri.quantity, cri.price_at_return "
            "FROM Customer_Return_Items cri "
            "JOIN Product p ON cri.product_id = p.product_id "
            "WHERE cri.return_id = ?",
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

    def delete_sales_bill(self):
        """Deletes a customer sales bill, cascades balances, and recalculates product quantities."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("BEGIN TRANSACTION")

            cursor.execute(
                "SELECT customer_id, distributor_id "
                "FROM Customer_Sales_Bills WHERE sales_bill_id = ?",
                (self.operation_id,),
            )
            result = cursor.fetchone()
            if not result:
                return False, "الفاتورة غير موجودة"
            customer_id, distributor_id = result

            cursor.execute(
                "SELECT DISTINCT product_id FROM Customer_Sales_Bill_Items "
                "WHERE sales_bill_id = ?",
                (self.operation_id,),
            )
            affected_product_ids = [row[0] for row in cursor.fetchall()]

            cursor.execute(
                "DELETE FROM Customer_Sales_Bills WHERE sales_bill_id = ?",
                (self.operation_id,),
            )

            cascade_customer_balances(cursor, customer_id, distributor_id)

            for pid in affected_product_ids:
                recalculate_product_wac_and_quantity(cursor, pid)

            self.conn.commit()
            return True, "تم حذف الفاتورة بنجاح"

        except Exception as e:
            self.conn.rollback()
            logger.error(
                "Failed to delete sales bill %s: %s",
                self.operation_id,
                e,
                exc_info=True,
            )
            return False, f"حدث خطأ أثناء الحذف: {e}"

    def delete_payment(self):
        """Deletes a customer payment, adjusts the wallet, and cascades balances."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("BEGIN TRANSACTION")

            cursor.execute(
                "SELECT customer_id, distributor_id, wallet_id, amount_paid "
                "FROM Customer_Pays WHERE pay_id = ?",
                (self.operation_id,),
            )
            result = cursor.fetchone()
            if not result:
                return False, "الدفعة غير موجودة"
            customer_id, distributor_id, wallet_id, amount_paid = result

            # Customer payment had ADDED to wallet → subtract to reverse
            cursor.execute(
                "UPDATE Wallets SET current_balance = round(current_balance - ?, 2) "
                "WHERE wallet_id = ?",
                (amount_paid, wallet_id),
            )

            cursor.execute(
                "DELETE FROM Customer_Pays WHERE pay_id = ?",
                (self.operation_id,),
            )

            cascade_customer_balances(cursor, customer_id, distributor_id)

            self.conn.commit()
            return True, "تم حذف الدفعة بنجاح"

        except Exception as e:
            self.conn.rollback()
            logger.error(
                "Failed to delete customer payment %s: %s",
                self.operation_id,
                e,
                exc_info=True,
            )
            return False, f"حدث خطأ أثناء الحذف: {e}"

    def delete_return(self):
        """Deletes a customer return, cascades balances, and recalculates product quantities."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("BEGIN TRANSACTION")

            cursor.execute(
                "SELECT customer_id, distributor_id "
                "FROM Customer_Returns WHERE return_id = ?",
                (self.operation_id,),
            )
            result = cursor.fetchone()
            if not result:
                return False, "المرتجع غير موجود"
            customer_id, distributor_id = result

            cursor.execute(
                "SELECT DISTINCT product_id FROM Customer_Return_Items "
                "WHERE return_id = ?",
                (self.operation_id,),
            )
            affected_product_ids = [row[0] for row in cursor.fetchall()]

            cursor.execute(
                "DELETE FROM Customer_Returns WHERE return_id = ?",
                (self.operation_id,),
            )

            cascade_customer_balances(cursor, customer_id, distributor_id)

            for pid in affected_product_ids:
                recalculate_product_wac_and_quantity(cursor, pid)

            self.conn.commit()
            return True, "تم حذف المرتجع بنجاح"

        except Exception as e:
            self.conn.rollback()
            logger.error(
                "Failed to delete customer return %s: %s",
                self.operation_id,
                e,
                exc_info=True,
            )
            return False, f"حدث خطأ أثناء الحذف: {e}"

    # =================================================================
    # EDIT operations
    # =================================================================

    def edit_payment(self, new_amount, new_date):
        """Edits a customer payment amount and/or date.

        Customer payments ADD to wallet, so:
        - Reverse: wallet -= old_amount
        - Apply:   wallet += new_amount
        - Net delta on wallet = new_amount - old_amount

        Returns:
            (True, success_msg) or (False, error_msg)
        """
        cursor = self.conn.cursor()
        try:
            cursor.execute("BEGIN TRANSACTION")

            cursor.execute(
                "SELECT customer_id, distributor_id, wallet_id, amount_paid, date "
                "FROM Customer_Pays WHERE pay_id = ?",
                (self.operation_id,),
            )
            result = cursor.fetchone()
            if not result:
                return False, "الدفعة غير موجودة"
            customer_id, distributor_id, wallet_id, old_amount, old_date = result

            # Net wallet adjustment: customer payment increases wallet,
            # so reducing payment means reducing wallet balance
            wallet_delta = round(new_amount - old_amount, 2)
            if wallet_delta != 0:
                cursor.execute(
                    "SELECT current_balance FROM Wallets WHERE wallet_id = ?",
                    (wallet_id,),
                )
                wallet_balance = cursor.fetchone()[0]
                # If reducing the payment (wallet_delta < 0), wallet loses money
                if wallet_balance + wallet_delta < 0:
                    self.conn.rollback()
                    return False, "رصيد الخزنة غير كافٍ لإتمام التعديل."

                cursor.execute(
                    "UPDATE Wallets SET current_balance = round(current_balance + ?, 2) "
                    "WHERE wallet_id = ?",
                    (wallet_delta, wallet_id),
                )

            # Update the payment record
            cursor.execute(
                "UPDATE Customer_Pays SET amount_paid = ?, date = ? WHERE pay_id = ?",
                (new_amount, new_date, self.operation_id),
            )

            # Cascade customer balances
            cascade_customer_balances(cursor, customer_id, distributor_id)

            # Audit log
            log_edits(
                cursor,
                "Customer_Pays",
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
                "Failed to edit customer payment %s: %s",
                self.operation_id,
                e,
                exc_info=True,
            )
            return False, f"حدث خطأ أثناء التعديل: {e}"

    def edit_sales_bill(self, updated_data):
        """Edits a customer sales bill header and items.

        Args:
            updated_data: dict with keys:
                date, total_amount, is_paid,
                items: list of {product_id, quantity, price, discount}

        Returns:
            (True, success_msg) or (False, error_msg)
        """
        cursor = self.conn.cursor()
        try:
            cursor.execute("BEGIN TRANSACTION")

            cursor.execute(
                "SELECT customer_id, distributor_id, date, total_amount, is_paid "
                "FROM Customer_Sales_Bills WHERE sales_bill_id = ?",
                (self.operation_id,),
            )
            result = cursor.fetchone()
            if not result:
                return False, "الفاتورة غير موجودة"
            customer_id, distributor_id, old_date, old_total, old_is_paid = result

            # Collect old affected products
            cursor.execute(
                "SELECT DISTINCT product_id "
                "FROM Customer_Sales_Bill_Items WHERE sales_bill_id = ?",
                (self.operation_id,),
            )
            old_product_ids = {row[0] for row in cursor.fetchall()}

            # Update header
            cursor.execute(
                "UPDATE Customer_Sales_Bills "
                "SET date = ?, total_amount = ?, is_paid = ? "
                "WHERE sales_bill_id = ?",
                (
                    updated_data["date"],
                    updated_data["total_amount"],
                    updated_data["is_paid"],
                    self.operation_id,
                ),
            )

            # Delete old items, insert new
            cursor.execute(
                "DELETE FROM Customer_Sales_Bill_Items WHERE sales_bill_id = ?",
                (self.operation_id,),
            )
            new_product_ids = set()
            for item in updated_data["items"]:
                cursor.execute(
                    "INSERT INTO Customer_Sales_Bill_Items "
                    "(quantity, price_per_item, discount_per_item, product_id, sales_bill_id) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        item["quantity"],
                        item["price"],
                        item["discount"],
                        item["product_id"],
                        self.operation_id,
                    ),
                )
                new_product_ids.add(item["product_id"])

            # Cascade & recalculate
            cascade_customer_balances(cursor, customer_id, distributor_id)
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
                "Customer_Sales_Bills",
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
                "Failed to edit sales bill %s: %s", self.operation_id, e, exc_info=True
            )
            return False, f"حدث خطأ أثناء التعديل: {e}"

    def edit_return(self, updated_data):
        """Edits a customer return header and items.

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
                "SELECT customer_id, distributor_id, date, total_amount, reason "
                "FROM Customer_Returns WHERE return_id = ?",
                (self.operation_id,),
            )
            result = cursor.fetchone()
            if not result:
                return False, "المرتجع غير موجود"
            customer_id, distributor_id, old_date, old_total, old_reason = result

            # Collect old affected products
            cursor.execute(
                "SELECT DISTINCT product_id FROM Customer_Return_Items WHERE return_id = ?",
                (self.operation_id,),
            )
            old_product_ids = {row[0] for row in cursor.fetchall()}

            # Update header
            cursor.execute(
                "UPDATE Customer_Returns SET date = ?, total_amount = ?, reason = ? "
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
                "DELETE FROM Customer_Return_Items WHERE return_id = ?",
                (self.operation_id,),
            )
            new_product_ids = set()
            for item in updated_data["items"]:
                cursor.execute(
                    "INSERT INTO Customer_Return_Items "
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
            cascade_customer_balances(cursor, customer_id, distributor_id)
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
                "Customer_Returns",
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
                "Failed to edit customer return %s: %s",
                self.operation_id,
                e,
                exc_info=True,
            )
            return False, f"حدث خطأ أثناء التعديل: {e}"
