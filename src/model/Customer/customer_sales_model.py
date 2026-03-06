import sqlite3
from logger import get_logger

logger = get_logger(__name__)


class CustomerSalesModel:
    def __init__(self, db_conn):
        self.conn = db_conn
        self.cursor = self.conn.cursor()

    # --- NEW: Powerful function for product validation ---
    def get_product_details_by_name(self, product_name, distributor_id):
        """
        Validates a product by name and distributor ownership.
        Returns a tuple: (status, data)
        status: "OK", "NOT_FOUND", "WRONG_DISTRIBUTOR"
        data: Product details dictionary if "OK", otherwise None.
        """
        try:
            self.cursor.execute(
                "SELECT product_id, name, selling_price, available_quantity, distributor_id FROM Product WHERE name = ?",
                (product_name,),
            )
            result = self.cursor.fetchone()

            if not result:
                return "NOT_FOUND", None

            prod_id, name, price, stock, prod_dist_id = result

            if prod_dist_id != distributor_id:
                return "WRONG_DISTRIBUTOR", None

            product_data = {"id": prod_id, "name": name, "price": price, "stock": stock}
            return "OK", product_data

        except sqlite3.Error as e:
            logger.error(
                "Database error in get_product_details_by_name: %s", e, exc_info=True
            )
            return "DB_ERROR", None

    def get_distributor_id_by_name(self, distributor_name):
        try:
            self.cursor.execute(
                "SELECT distributor_id FROM Distributor WHERE name = ?",
                (distributor_name,),
            )
            result = self.cursor.fetchone()
            return result[0] if result else None
        except sqlite3.Error as e:
            logger.error(
                "Database error in get_distributor_id_by_name: %s", e, exc_info=True
            )
            return None

    def get_customers_by_distributor(self, distributor_id):
        try:
            self.cursor.execute(
                """
                SELECT c.customer_id, c.name
                FROM Customer c
                LEFT JOIN Customer_Distributor_Accounts cda ON c.customer_id = cda.customer_id
                WHERE cda.distributor_id = ?
                ORDER BY c.name
            """,
                (distributor_id,),
            )
            return self.cursor.fetchall()
        except sqlite3.Error as e:
            logger.error(
                "Database error in get_customers_by_distributor: %s", e, exc_info=True
            )
            return []

    def add_sales_transaction(self, data):
        try:
            self.cursor.execute("BEGIN TRANSACTION")
            self.cursor.execute(
                """
                SELECT current_balance, current_quantity FROM Customer_Distributor_Accounts
                WHERE customer_id = ? AND distributor_id = ?
            """,
                (data["customer_id"], data["distributor_id"]),
            )
            balance_before, quantity_before = self.cursor.fetchone()
            balance_after = (
                round(balance_before + data["total_amount"], 2)
                if data["is_paid"] == 0
                else balance_before
            )
            # TODO: When is_paid == 1 (cash), no wallet is credited. Add wallet_id to schema
            # and credit the selected wallet to maintain accurate accounting.
            self.cursor.execute(
                """
                INSERT INTO Customer_Sales_Bills (date, total_amount, is_paid, balance_before, balance_after, customer_id, distributor_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    data["date"],
                    data["total_amount"],
                    data["is_paid"],
                    balance_before,
                    balance_after,
                    data["customer_id"],
                    data["distributor_id"],
                ),
            )
            sales_bill_id = self.cursor.lastrowid
            total_sold_quantity = 0
            for item in data["items_list"]:
                # Check available stock before subtracting
                self.cursor.execute(
                    "SELECT available_quantity, name FROM Product WHERE product_id = ?",
                    (item["product_id"],),
                )
                current_stock, p_name = self.cursor.fetchone()
                if current_stock < item["quantity"]:
                    raise sqlite3.Error(
                        f"الكمية المتاحة للصنف '{p_name}' ({current_stock}) أقل من الكمية المطلوبة ({item['quantity']})."
                    )

                total_sold_quantity += item["quantity"]
                self.cursor.execute(
                    """
                    INSERT INTO Customer_Sales_Bill_Items (quantity, price_per_item, discount_per_item, product_id, sales_bill_id)
                    VALUES (?, ?, ?, ?, ?)
                """,
                    (
                        item["quantity"],
                        item["price"],
                        item["discount"],
                        item["product_id"],
                        sales_bill_id,
                    ),
                )
                self.cursor.execute(
                    "UPDATE Product SET available_quantity = available_quantity - ? WHERE product_id = ?",
                    (item["quantity"], item["product_id"]),
                )
                if item["initial_price"] == 0:
                    self.cursor.execute(
                        "UPDATE Product SET selling_price = ? WHERE product_id = ?",
                        (item["price"], item["product_id"]),
                    )
            quantity_after = quantity_before + total_sold_quantity
            self.cursor.execute(
                """
                UPDATE Customer_Distributor_Accounts SET current_balance = ?, current_quantity = ?
                WHERE customer_id = ? AND distributor_id = ?
            """,
                (
                    balance_after,
                    quantity_after,
                    data["customer_id"],
                    data["distributor_id"],
                ),
            )
            self.conn.commit()
            return True, {
                "sales_bill_id": sales_bill_id,
                "balance_before": balance_before,
                "balance_after": balance_after,
            }
        except sqlite3.Error as e:
            self.conn.rollback()
            logger.error(
                "Transaction failed in add_sales_transaction: %s", e, exc_info=True
            )
            return False, f"حدث خطأ أثناء حفظ الفاتورة: {e}"

    def get_distributor_logo_by_name(self, distributor_name):
        try:
            self.cursor.execute(
                "SELECT logo_path FROM Distributor WHERE name = ?", (distributor_name,)
            )
            result = self.cursor.fetchone()
            return result[0] if result and result[0] else None
        except Exception as e:
            logger.error("Error fetching logo path: %s", e, exc_info=True)
            return None
