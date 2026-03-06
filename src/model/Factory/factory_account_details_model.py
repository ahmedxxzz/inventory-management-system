from logger import get_logger

logger = get_logger(__name__)


class FactoryAccountDetailsModel:
    def __init__(self, db_conn, factory_id):
        self.db_conn = db_conn
        self.cursor = self.db_conn.cursor()
        self.factory_id = factory_id

    def get_factory_name(self):
        self.cursor.execute(
            "SELECT name FROM Factories WHERE factory_id = ?", (self.factory_id,)
        )
        return self.cursor.fetchone()[0]

    def get_factory_data(self):
        self.cursor.execute(
            "SELECT current_balance, current_quantity FROM Factories WHERE factory_id = ?",
            (self.factory_id,),
        )
        return self.cursor.fetchone()

    def get_factor_transactions(self):
        purchases_transactions = self.cursor.execute(
            "SELECT purchases_bill_id, date, 'فاتورة شراء', total_amount FROM Factory_Purchases_Bills WHERE factory_id = ?",
            (self.factory_id,),
        ).fetchall()
        pays_transactions = self.cursor.execute(
            "SELECT pay_id, date, 'دفعة', amount_paid FROM Factory_Pays WHERE factory_id = ?",
            (self.factory_id,),
        ).fetchall()
        returns_transactions = self.cursor.execute(
            "SELECT return_id, date, 'مرتجع', total_amount FROM Factory_Returns WHERE factory_id = ?",
            (self.factory_id,),
        ).fetchall()
        all_transactions = (
            purchases_transactions + pays_transactions + returns_transactions
        )
        return sorted(all_transactions, key=lambda t: t[1], reverse=True)

    def update_factory_name(self, new_name):
        """Updates the factory name in the database.

        Args:
            new_name: The new factory name

        Returns:
            tuple: (success: bool, error_message: str or None)
        """
        try:
            # Check if name already exists for another factory
            self.cursor.execute(
                "SELECT factory_id FROM Factories WHERE name = ? AND factory_id != ?",
                (new_name, self.factory_id),
            )
            if self.cursor.fetchone():
                return False, "اسم المصنع موجود بالفعل"

            self.cursor.execute(
                "UPDATE Factories SET name = ? WHERE factory_id = ?",
                (new_name, self.factory_id),
            )
            self.db_conn.commit()
            return True, None
        except Exception as e:
            logger.error("Failed to update factory name: %s", e, exc_info=True)
            return False, str(e)
