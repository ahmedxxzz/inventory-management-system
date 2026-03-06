import datetime
from logger import get_logger

logger = get_logger(__name__)


class ExtraCostModel:
    def __init__(self, db_conn):
        self.conn = db_conn
        self.cursor = self.conn.cursor()

    def get_ExtraCosts(self):
        return self.cursor.execute(
            """
                                   SELECT 
                                        EC.description, 
                                        EC.date, 
                                        EC.amount, 
                                        WA.name  
                                    FROM 
                                        Costs as EC 
                                    INNER JOIN 
                                        Wallets AS WA 
                                        ON EC.wallet_id = WA.wallet_id
                                    """
        ).fetchall()

    def get_wallets(self):
        data = self.cursor.execute("SELECT name FROM Wallets").fetchall()
        wallet_values = []
        for i in data:
            wallet_values.append(i[0])
        return wallet_values

    def get_wallet_id_from_name(self, name):
        self.cursor.execute("SELECT wallet_id FROM Wallets WHERE name = ?", (name,))
        return self.cursor.fetchone()[0]

    def save_adds(self, description, price, wallet):
        try:
            date = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            wallet_id = self.get_wallet_id_from_name(wallet)
            # Check wallet balance before deducting
            self.cursor.execute(
                "SELECT current_balance FROM Wallets WHERE wallet_id = ?", (wallet_id,)
            )
            wallet_balance = self.cursor.fetchone()[0]
            if wallet_balance < price:
                return (
                    False,
                    f"رصيد الخزنة ({wallet_balance:.2f}) غير كافٍ لإتمام العملية ({price:.2f}).",
                )
            self.cursor.execute(
                "INSERT INTO Costs (description, date, amount,  wallet_id) VALUES (?, ?, ?, ?);",
                (description, date, price, wallet_id),
            )
            self.cursor.execute(
                "UPDATE Wallets SET current_balance = round(current_balance - ?, 2) WHERE wallet_id = ?",
                (price, wallet_id),
            )
            self.conn.commit()
            return True, None
        except Exception as e:
            self.conn.rollback()
            logger.error("Failed to save extra cost: %s", e, exc_info=True)
            return False, e
