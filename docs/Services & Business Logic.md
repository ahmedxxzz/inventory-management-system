# Services & Business Logic Documentation

## Overview

The service layer (`core/services/`) contains four modules that encapsulate the core business logic of the Inventory Management System. All service functions that modify data **must be called inside `transaction.atomic()`**.

---

## 1. Balance Cascade Service

**File:** `core/services/balance_cascade.py`

### Purpose

Maintains the integrity of the ledger-style `balance_before` / `balance_after` fields on every transaction. When any transaction is inserted, updated, or deleted, the cascade service **replays all transactions from the beginning** to recalculate every snapshot.

### Functions

#### `cascade_factory_balances(factory_id)` → `(final_balance, final_quantity)`

1. **Fetches** all `FactoryPurchaseBill`, `FactoryPay`, and `FactoryReturn` records for the given factory
2. **Sorts** chronologically by `(date, type_order, pk)` where type_order is: purchase=0, payment=1, return=2
3. **Replays** each transaction:
   - **Purchase (credit/آجل):** `balance += amount`, `quantity += items_qty`
   - **Purchase (cash/نقدي):** `quantity += items_qty` (balance unchanged)
   - **Payment:** `balance -= amount`
   - **Return:** `balance -= amount`, `quantity -= items_qty`
4. **Saves** each transaction's `balance_before` and `balance_after`
5. **Updates** the `Factory` record: `current_balance`, `current_quantity`, `last_purchase_date`

#### `cascade_customer_balances(customer_id, distributor_id)` → `(final_balance, final_quantity)`

Same algorithm for the customer side:
1. **Fetches** all `CustomerSalesBill`, `CustomerPay`, and `CustomerReturn` for the customer+distributor pair
2. **Sorts** by `(date, type_order, pk)` where type_order is: sale=0, payment=1, return=2
3. **Replays** each transaction:
   - **Sale (credit):** `balance += amount`, `quantity += items_qty`
   - **Sale (cash):** `quantity += items_qty` (balance unchanged)
   - **Payment:** `balance -= amount`
   - **Return:** `balance -= amount`, `quantity -= items_qty`
4. **Updates** `CustomerDistributorAccount`: `current_balance`, `current_quantity`, `last_payment_date`

### Sort Order Rationale

Transactions on the **same date** are ordered by type (purchase/sale first, then payment, then return) then by primary key. This ensures deterministic, reproducible results regardless of insertion order.

### When to Call

- After **creating** a new transaction (not strictly needed for create, but used after edits/deletes)
- After **editing** any transaction field that affects balances (amount, is_paid, items)
- After **deleting** any transaction

---

## 2. WAC Recalculator

**File:** `core/services/wac_recalculator.py`

### Purpose

Maintains `Product.weighted_average_cost` and `Product.available_quantity` by replaying all inventory events for a product.

### Function

#### `recalculate_product_wac_and_quantity(product_id)` → `(final_wac, final_quantity)`

1. **Collects** four types of events:

   | Event Type        | Source Table                  | Qty Effect | WAC Effect    |
   | ----------------- | ----------------------------- | ---------- | ------------- |
   | Purchase          | `FactoryPurchaseBillItem`     | +qty       | Recalculated  |
   | Factory Return    | `FactoryReturnItem`           | −qty       | Unchanged     |
   | Customer Sale     | `CustomerSalesBillItem`       | −qty       | Unchanged     |
   | Customer Return   | `CustomerReturnItem`          | +qty       | Unchanged     |

2. **Sorts** by `(date, type_order, parent_pk)` with type_order: purchase=0, factory_return=1, customer_sale=2, customer_return=3

3. **Replays** events:
   - **Purchase:** Calculates net price = `price_per_item - discount_per_item`, then applies the WAC formula:
     ```
     new_wac = (running_qty × running_wac + new_qty × net_price) / (running_qty + new_qty)
     ```
     Updates both `running_qty` and `running_wac`
   - **Factory Return / Customer Sale:** `running_qty -= event_qty`
   - **Customer Return:** `running_qty += event_qty`

4. **Persists** `Product.weighted_average_cost` and `Product.available_quantity`

### WAC Formula Details

The **Weighted Average Cost** is recalculated only on purchase events:

$$WAC_{new} = \frac{(Q_{existing} \times WAC_{existing}) + (Q_{new} \times P_{net})}{Q_{existing} + Q_{new}}$$

Where:
- $Q_{existing}$ = current quantity in stock
- $WAC_{existing}$ = current weighted average cost
- $Q_{new}$ = quantity being purchased
- $P_{net}$ = price per item − discount per item

If total quantity becomes 0 or negative, WAC is set to the net purchase price.

### When to Call

- After any transaction that changes product quantities (purchase, return, sale)
- After editing or deleting such transactions
- Must recalculate for **every affected product** (not just the primary one)

---

## 3. Edit Logger

**File:** `core/services/edit_logger.py`

### Purpose

Provides a field-level audit trail by recording every changed field value in the `EditLog` table.

### Function

#### `log_edits(table_name, record_id, changes)`

**Parameters:**
- `table_name` (str): Name of the database table being edited (e.g., `"Factory_Purchases_Bills"`)
- `record_id` (int): Primary key of the record being edited
- `changes` (list): List of `(field_name, old_value, new_value)` tuples

**Behavior:**
1. Filters out tuples where `str(old_value) == str(new_value)` (no actual change)
2. Creates `EditLog` records with today's date via `bulk_create()`
3. Does nothing if no actual changes detected

### Usage Pattern

```python
changes = []
if str(bill.date) != new_date:
    changes.append(("date", str(bill.date), new_date))
if bill.is_paid != new_is_paid:
    changes.append(("is_paid", bill.is_paid, new_is_paid))
if bill.total_amount != total_amount:
    changes.append(("total_amount", bill.total_amount, total_amount))

# ... perform the actual edit ...

if changes:
    log_edits("Factory_Purchases_Bills", pk, changes)
```

### Tables That Log Edits

| Operation                  | Table logged                    |
| -------------------------- | ------------------------------- |
| Edit factory purchase      | `Factory_Purchases_Bills`       |
| Edit factory payment       | `Factory_Pays`                  |
| Edit factory return        | `Factory_Returns`               |
| Edit factory name          | `Factories`                     |
| Edit customer sales        | `Customer_Sales_Bills`          |
| Edit customer payment      | `Customer_Pays`                 |
| Edit customer return       | `Customer_Returns`              |
| Edit customer name         | `Customer`                      |

---

## 4. Notification Service

**File:** `core/services/notification_service.py`

### Purpose

Automatically generates system notifications for conditions that require attention. Invoked by the `NotificationMiddleware` at most once per hour.

### Master Function

#### `generate_all_notifications()`

Runs all three notification checks in sequence.

### Check 1: Stale Factories (`_check_stale_factories`)

**Trigger:** `Factory.last_purchase_date` is older than 7 days ago.

**Behavior:**
1. Queries factories where `last_purchase_date < (today - 7 days)`
2. For each stale factory, checks if an **unseen** `stale_factory` notification already exists for that factory
3. If not, creates a new notification with message: `"لم تتم أي عملية شراء من مصنع '{name}' منذ أكثر من أسبوع."`

**reference_id** → `Factory.pk`

### Check 2: Late Customer Payments (`_check_late_customer_payments`)

**Trigger:** `CustomerDistributorAccount` with `current_balance > 0` and `last_payment_date` more than 1 week ago.

**Behavior:**
1. Calculates `weeks_late = (today - last_payment_date).days // 7`
2. For accounts with `weeks_late > 0`:
   - If an **unseen** notification exists → **updates** its message with current week count
   - If no unseen notification exists → checks if the last notification already shows the same week count (avoids duplicate after mark-seen)
   - If truly new → creates notification with message: `"العميل '{name}' (موزع: {dist}) لم يدفع منذ {weeks_late} أسابيع."`

**reference_id** → `CustomerDistributorAccount.pk`

### Check 3: Low Stock (`_check_low_stock`)

**Trigger:** `Product.available_quantity < Product.low_stock_threshold`

**Behavior:**
1. Queries products below threshold
2. Skips if an **unseen** `low_stock` notification already exists for that product
3. Creates notification with message: `"تنبيه نقص مخزون: الصنف '{name}' لديه {qty} قطعة متبقية فقط."`

**reference_id** → `Product.pk`

### Idempotency

All checks are **idempotent** — running them multiple times has the same effect as running once. They skip creation when an unseen notification already exists for the same reference.

---

## 5. Transaction Atomicity Patterns

### Standard Write Operation Flow

```mermaid
flowchart TD
    A[View receives POST request] --> B["@transaction.atomic begins"]
    B --> C[Validate input data]
    C -->|Invalid| D[Return error message]
    C -->|Valid| E["select_for_update() on parent entity"]
    E --> F[Create transaction record]
    F --> G[Create line items if applicable]
    G --> H[Update entity aggregates<br/>balance, quantity, dates]
    H --> I[Commit — atomic block ends]
    I --> J[Redirect with success message]
```

### Edit Operation Flow

```mermaid
flowchart TD
    A[View receives POST edit request] --> B["@transaction.atomic begins"]
    B --> C[Fetch existing record]
    C --> D[Parse new values from POST]
    D --> E[Build changes list for audit]
    E --> F[Delete old line items]
    F --> G[Create new line items]
    G --> H[Update record fields]
    H --> I["log_edits() — audit trail"]
    I --> J["cascade_*_balances() — replay all"]
    J --> K["recalculate_product_wac_and_quantity() — per product"]
    K --> L[Commit]
    L --> M[Redirect with success message]
```

### Delete Operation Flow

```mermaid
flowchart TD
    A[View receives POST delete request] --> B["@transaction.atomic begins"]
    B --> C[Fetch record and note entity IDs]
    C --> D{Is payment?}
    D -->|Yes| E[Reverse wallet balance change]
    D -->|No| F[Continue]
    E --> F
    F --> G[Delete record<br/>CASCADE deletes items]
    G --> H["cascade_*_balances() — replay all"]
    H --> I["recalculate_product_wac_and_quantity() — per product"]
    I --> J[Commit]
    J --> K[Redirect with success message]
```

---

## 6. Cross-Cutting Concern: Wallet Balance

Wallet balances are updated in **four** places:

| Operation               | Wallet Effect                    | Service Used?  |
| ----------------------- | -------------------------------- | -------------- |
| Factory payment         | Wallet balance **decreases**     | Direct update  |
| Customer payment        | Wallet balance **increases**     | Direct update  |
| Cost entry              | Wallet balance **decreases**     | Direct update  |
| Transaction edit/delete | Wallet balance **adjusted by diff** | Direct update |

**Note:** Wallet balances are NOT part of the cascade service — they are adjusted directly in the view, because wallets don't have ledger-style before/after snapshots.
