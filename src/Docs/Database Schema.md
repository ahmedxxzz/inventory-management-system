# Database Schema — Inventory Management System V3

## Overview

The database is a single SQLite file (`IMS.db`) created automatically on first launch. It contains **14 tables** organized into four logical groups:

1. **Core Entity Tables** — Distributors, Products, Factories, Customers, Wallets
2. **Factory Transaction Tables** — Purchases, Payments, Returns (with ledger snapshots)
3. **Customer Transaction Tables** — Sales, Payments, Returns (with ledger snapshots)
4. **General Tables** — Costs, Notifications, Edit Log

Foreign keys are enforced via `PRAGMA foreign_keys = ON` at every connection.

---

## Entity Relationship Summary

```
Distributor ──┬── Product (1:N via distributor_id)
              └── Customer_Distributor_Accounts (1:N via distributor_id)

Customer ──── Customer_Distributor_Accounts (1:N via customer_id)

Factories ──┬── Factory_Purchases_Bills (1:N)
            ├── Factory_Pays (1:N)
            └── Factory_Returns (1:N)

Factory_Purchases_Bills ──── Factory_Purchases_Bill_Items (1:N, CASCADE)
Factory_Returns ──── Factory_Return_Items (1:N, CASCADE)

Customer_Sales_Bills ──── Customer_Sales_Bill_Items (1:N, CASCADE)
Customer_Returns ──── Customer_Return_Items (1:N, CASCADE)

Wallets ──┬── Factory_Pays (1:N via wallet_id)
          ├── Customer_Pays (1:N via wallet_id)
          └── Costs (1:N via wallet_id)
```

---

## 1. Core Entity Tables

### Distributor
Represents a product distributor/brand. Products belong to distributors, and customers have per-distributor accounts.

| Column         | Type    | Constraints              | Description                    |
|----------------|---------|--------------------------|--------------------------------|
| distributor_id | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier              |
| name           | TEXT    | NOT NULL UNIQUE           | Distributor name               |
| logo_path      | TEXT    | —                         | Path to distributor logo image |

---

### Product
A sellable/purchasable product. Each product belongs to exactly one distributor.

| Column                | Type    | Constraints              | Description                                       |
|-----------------------|---------|--------------------------|---------------------------------------------------|
| product_id            | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier                                 |
| name                  | TEXT    | NOT NULL                  | Product name                                      |
| weighted_average_cost | NUMERIC | NOT NULL DEFAULT 0.00     | WAC — recalculated on every purchase              |
| selling_price         | NUMERIC | NOT NULL DEFAULT 0.00     | Last selling price to customers                   |
| available_quantity    | INTEGER | NOT NULL DEFAULT 0        | Current stock on hand                             |
| low_stock_threshold   | INTEGER | NOT NULL DEFAULT 20       | Threshold for low-stock notifications             |
| distributor_id        | INTEGER | NOT NULL, FK → Distributor | Owning distributor                               |

**WAC Calculation:** `(old_qty × old_WAC + new_qty × net_purchase_price) / (old_qty + new_qty)`

---

### Factories
A factory/supplier entity.

| Column             | Type    | Constraints              | Description                          |
|--------------------|---------|--------------------------|--------------------------------------|
| factory_id         | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier                    |
| name               | TEXT    | NOT NULL UNIQUE           | Factory name                         |
| current_balance    | NUMERIC | NOT NULL DEFAULT 0.00     | Outstanding debt to this factory     |
| current_quantity   | INTEGER | NOT NULL DEFAULT 0        | Total quantity purchased (net)       |
| last_purchase_date | TEXT    | —                         | Date of most recent purchase bill    |

**Balance logic:**
- Purchase (credit) → balance increases
- Payment → balance decreases
- Return → balance decreases

---

### Customer
A customer entity (referred to as "مكتب" / office in the UI).

| Column      | Type    | Constraints              | Description        |
|-------------|---------|--------------------------|---------------------|
| customer_id | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier   |
| name        | TEXT    | NOT NULL UNIQUE           | Customer name       |

---

### Customer_Distributor_Accounts
Junction table giving each customer a separate account per distributor.

| Column           | Type    | Constraints                      | Description                        |
|------------------|---------|----------------------------------|------------------------------------|
| account_id       | INTEGER | PRIMARY KEY AUTOINCREMENT         | Unique identifier                  |
| customer_id      | INTEGER | NOT NULL, FK → Customer           | Link to customer                   |
| distributor_id   | INTEGER | NOT NULL, FK → Distributor        | Link to distributor                |
| current_balance  | NUMERIC | NOT NULL DEFAULT 0.00             | Outstanding debt from customer     |
| current_quantity | INTEGER | NOT NULL DEFAULT 0                | Total quantity sold (net)          |
| last_payment_date| TEXT    | —                                 | Date of most recent payment        |

**UNIQUE constraint:** `(customer_id, distributor_id)` — one account per pair.

---

### Wallets
Cash box / safe entity for tracking physical cash holdings.

| Column          | Type    | Constraints              | Description              |
|-----------------|---------|--------------------------|--------------------------|
| wallet_id       | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier        |
| name            | TEXT    | NOT NULL UNIQUE           | Wallet name              |
| current_balance | NUMERIC | NOT NULL DEFAULT 0.00     | Available cash balance   |

---

## 2. Factory Transaction Tables

All transaction tables include **ledger snapshots** (`balance_before`, `balance_after`) for audit trail integrity.

### Factory_Purchases_Bills
Header for a factory purchase bill.

| Column            | Type    | Constraints              | Description                              |
|-------------------|---------|--------------------------|------------------------------------------|
| purchases_bill_id | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier                        |
| date              | TEXT    | NOT NULL                  | Purchase date (YYYY-MM-DD)               |
| total_amount      | NUMERIC | NOT NULL                  | Sum of all items in this bill            |
| is_paid           | INTEGER | NOT NULL DEFAULT 0        | 0 = credit (آجل), 1 = cash (نقدي)       |
| balance_before    | NUMERIC | NOT NULL                  | Factory balance before this transaction  |
| balance_after     | NUMERIC | NOT NULL                  | Factory balance after this transaction   |
| factory_id        | INTEGER | NOT NULL, FK → Factories  | Purchasing factory                       |

---

### Factory_Purchases_Bill_Items
Line items for a purchase bill.

| Column            | Type    | Constraints                                      | Description                    |
|-------------------|---------|--------------------------------------------------|--------------------------------|
| bill_item_id      | INTEGER | PRIMARY KEY AUTOINCREMENT                         | Unique identifier              |
| quantity          | INTEGER | NOT NULL                                          | Quantity purchased             |
| price_per_item    | NUMERIC | NOT NULL                                          | Unit price                     |
| discount_per_item | NUMERIC | NOT NULL DEFAULT 0.00                             | Discount per unit              |
| purchases_bill_id | INTEGER | NOT NULL, FK → Factory_Purchases_Bills ON DELETE CASCADE | Parent bill               |
| product_id        | INTEGER | NOT NULL, FK → Product                            | Product being purchased        |

---

### Factory_Pays
A payment made to a factory.

| Column         | Type    | Constraints              | Description                              |
|----------------|---------|--------------------------|------------------------------------------|
| pay_id         | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier                        |
| amount_paid    | NUMERIC | NOT NULL                  | Amount paid                              |
| date           | TEXT    | NOT NULL                  | Payment date                             |
| balance_before | NUMERIC | NOT NULL                  | Factory balance before                   |
| balance_after  | NUMERIC | NOT NULL                  | Factory balance after                    |
| factory_id     | INTEGER | NOT NULL, FK → Factories  | Target factory                           |
| wallet_id      | INTEGER | NOT NULL, FK → Wallets    | Source wallet (deducted from)            |

---

### Factory_Returns
Header for a return-to-factory transaction.

| Column         | Type    | Constraints              | Description                              |
|----------------|---------|--------------------------|------------------------------------------|
| return_id      | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier                        |
| date           | TEXT    | NOT NULL                  | Return date                              |
| total_amount   | NUMERIC | NOT NULL                  | Total monetary value of returned items   |
| balance_before | NUMERIC | NOT NULL                  | Factory balance before                   |
| balance_after  | NUMERIC | NOT NULL                  | Factory balance after                    |
| factory_id     | INTEGER | NOT NULL, FK → Factories  | Target factory                           |
| reason         | TEXT    | DEFAULT NULL              | Optional return reason                   |

---

### Factory_Return_Items
Line items for a factory return.

| Column          | Type    | Constraints                                       | Description                |
|-----------------|---------|---------------------------------------------------|----------------------------|
| return_item_id  | INTEGER | PRIMARY KEY AUTOINCREMENT                          | Unique identifier          |
| quantity        | INTEGER | NOT NULL                                           | Quantity returned          |
| price_at_return | NUMERIC | NOT NULL                                           | Unit price at return time  |
| return_id       | INTEGER | NOT NULL, FK → Factory_Returns ON DELETE CASCADE    | Parent return              |
| product_id      | INTEGER | NOT NULL, FK → Product                             | Product being returned     |

---

## 3. Customer Transaction Tables

### Customer_Sales_Bills
Header for a sales bill to a customer.

| Column         | Type    | Constraints              | Description                              |
|----------------|---------|--------------------------|------------------------------------------|
| sales_bill_id  | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier                        |
| date           | TEXT    | NOT NULL                  | Sales date                               |
| total_amount   | NUMERIC | NOT NULL                  | Bill total                               |
| is_paid        | INTEGER | NOT NULL DEFAULT 0        | 0 = credit, 1 = cash                    |
| balance_before | NUMERIC | NOT NULL                  | Account balance before                   |
| balance_after  | NUMERIC | NOT NULL                  | Account balance after                    |
| customer_id    | INTEGER | NOT NULL, FK → Customer   | Buyer                                    |
| distributor_id | INTEGER | NOT NULL, FK → Distributor | Scoped to distributor                   |

---

### Customer_Sales_Bill_Items
Line items for a sales bill.

| Column            | Type    | Constraints                                       | Description           |
|-------------------|---------|---------------------------------------------------|-----------------------|
| bill_item_id      | INTEGER | PRIMARY KEY AUTOINCREMENT                          | Unique identifier     |
| quantity          | INTEGER | NOT NULL                                           | Quantity sold         |
| price_per_item    | NUMERIC | NOT NULL                                           | Unit selling price    |
| discount_per_item | NUMERIC | NOT NULL DEFAULT 0.00                              | Discount per unit     |
| product_id        | INTEGER | NOT NULL, FK → Product                             | Product sold          |
| sales_bill_id     | INTEGER | NOT NULL, FK → Customer_Sales_Bills ON DELETE CASCADE | Parent bill         |

---

### Customer_Pays
A payment received from a customer.

| Column         | Type    | Constraints              | Description                              |
|----------------|---------|--------------------------|------------------------------------------|
| pay_id         | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier                        |
| date           | TEXT    | NOT NULL                  | Payment date                             |
| amount_paid    | NUMERIC | NOT NULL                  | Amount received                          |
| balance_before | NUMERIC | NOT NULL                  | Account balance before                   |
| balance_after  | NUMERIC | NOT NULL                  | Account balance after                    |
| wallet_id      | INTEGER | NOT NULL, FK → Wallets    | Destination wallet (credited)            |
| customer_id    | INTEGER | NOT NULL, FK → Customer   | Paying customer                          |
| distributor_id | INTEGER | NOT NULL, FK → Distributor | Scoped to distributor                   |

---

### Customer_Returns
Header for a customer return.

| Column         | Type    | Constraints              | Description                              |
|----------------|---------|--------------------------|------------------------------------------|
| return_id      | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier                        |
| date           | TEXT    | NOT NULL                  | Return date                              |
| total_amount   | NUMERIC | NOT NULL                  | Total monetary value                     |
| balance_before | NUMERIC | NOT NULL                  | Account balance before                   |
| balance_after  | NUMERIC | NOT NULL                  | Account balance after                    |
| customer_id    | INTEGER | NOT NULL, FK → Customer   | Returning customer                       |
| distributor_id | INTEGER | NOT NULL, FK → Distributor | Scoped to distributor                   |
| reason         | TEXT    | DEFAULT NULL              | Optional return reason                   |

---

### Customer_Return_Items
Line items for a customer return.

| Column          | Type    | Constraints                                        | Description               |
|-----------------|---------|-----------------------------------------------------|---------------------------|
| return_item_id  | INTEGER | PRIMARY KEY AUTOINCREMENT                            | Unique identifier         |
| price_at_return | NUMERIC | NOT NULL                                             | Unit price at return time |
| quantity        | INTEGER | NOT NULL                                             | Quantity returned         |
| return_id       | INTEGER | NOT NULL, FK → Customer_Returns ON DELETE CASCADE     | Parent return             |
| product_id      | INTEGER | NOT NULL, FK → Product                               | Product being returned    |

---

## 4. General Tables

### Costs
Extra/miscellaneous expenses deducted from a wallet.

| Column      | Type    | Constraints              | Description                |
|-------------|---------|--------------------------|----------------------------|
| cost_id     | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier          |
| amount      | NUMERIC | NOT NULL                  | Expense amount             |
| date        | TEXT    | NOT NULL                  | Date/time of expense       |
| description | TEXT    | NOT NULL                  | Description of expense     |
| wallet_id   | INTEGER | NOT NULL, FK → Wallets    | Wallet deducted from       |

---

### Notifications
System-generated alerts for stale factories, late payments, and low stock.

| Column          | Type    | Constraints              | Description                           |
|-----------------|---------|--------------------------|---------------------------------------|
| notification_id | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier                     |
| date            | TEXT    | NOT NULL                  | Date/time generated                   |
| message         | TEXT    | NOT NULL                  | Human-readable Arabic message         |
| status          | TEXT    | NOT NULL DEFAULT 'unseen' | 'unseen' or 'seen'                    |
| type            | TEXT    | NOT NULL                  | 'stale_factory', 'late_payment', 'low_stock' |
| reference_id    | INTEGER | —                         | FK to related entity (factory_id, account_id, product_id) |

---

### Edit_Log
Audit trail for field-level edits to transactions.

| Column     | Type    | Constraints              | Description                       |
|------------|---------|--------------------------|-----------------------------------|
| log_id     | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique identifier                 |
| table_name | TEXT    | NOT NULL                  | Table that was edited             |
| record_id  | INTEGER | NOT NULL                  | PK of the edited record           |
| field_name | TEXT    | NOT NULL                  | Column that changed               |
| old_value  | TEXT    | —                         | Previous value (as text)          |
| new_value  | TEXT    | —                         | New value (as text)               |
| edit_date  | TEXT    | NOT NULL                  | Timestamp of the edit             |

---

## Ledger Snapshot Design

Every transaction table stores `balance_before` and `balance_after`. This provides:

1. **Instant balance history** — no need to replay all transactions to see balances at any point
2. **Audit integrity** — any discrepancy between consecutive snapshots indicates data corruption
3. **Recalculation support** — `balance_cascade.py` replays all transactions chronologically and rewrites all snapshots when edits occur

---

## Migrations

Schema changes for existing databases are handled in `MainModel._run_migrations()`. Currently:
- Creates `Edit_Log` table if missing (added post-initial-release)
