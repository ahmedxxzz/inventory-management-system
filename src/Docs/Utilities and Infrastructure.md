# Utilities and Infrastructure Documentation

## Overview

This document covers the supporting infrastructure:
1. **Model Utilities** — Balance cascade, WAC recalculator, edit logger
2. **Logger** — Session-based logging
3. **Configuration** — App settings
4. **Shared UI Components** — Edit popups
5. **Reports** — PDF generation

---

## 1. Model Utilities (`model/utils/`)

### 1.1 Balance Cascade (`balance_cascade.py`)

**Purpose:** When a transaction is edited or deleted, the balance_before/balance_after snapshots in all subsequent transactions become stale. This utility replays ALL transactions for an entity chronologically and rewrites every snapshot.

#### `cascade_factory_balances(cursor, factory_id)`

Replays all factory transactions and recalculates:

**Step 1:** Fetch all transactions:
- `Factory_Purchases_Bills` (with item quantities)
- `Factory_Pays`
- `Factory_Returns` (with item quantities)

**Step 2:** Sort chronologically with deterministic ordering:
```
Sort key: (date, type_order, id)
Type order: purchase=0, payment=1, return=2
```

**Step 3:** Replay with running balance:
```
Purchase (credit): balance += amount, quantity += qty
Purchase (cash):   quantity += qty  (no balance change)
Payment:           balance -= amount
Return:            balance -= amount, quantity -= qty
```

**Step 4:** Update each transaction's `balance_before` and `balance_after`.

**Step 5:** Update `Factories` table: `current_balance`, `current_quantity`, `last_purchase_date`.

**Returns:** `(final_balance, final_quantity)`

#### `cascade_customer_balances(cursor, customer_id, distributor_id)`

Same logic for customer accounts, replaying:
- `Customer_Sales_Bills`
- `Customer_Pays`
- `Customer_Returns`

Updates `Customer_Distributor_Accounts`.

---

### 1.2 WAC Recalculator (`wac_recalculator.py`)

**Purpose:** Recalculates a product's Weighted Average Cost and available quantity by replaying every inventory event from scratch.

#### `recalculate_product_wac_and_quantity(cursor, product_id)`

**Events considered:**

| Event | Quantity Effect | WAC Effect |
|-------|----------------|------------|
| Factory Purchase | +qty | Recalculated |
| Factory Return | -qty | Unchanged |
| Customer Sale | -qty | Unchanged |
| Customer Return | +qty | Unchanged |

**WAC Formula (on purchase only):**
```
new_WAC = (running_qty × running_WAC + new_qty × net_price) / (running_qty + new_qty)
```

Where `net_price = price_per_item - discount_per_item`.

**Sort order:** `(date, type_order, id)` where:
- purchase=0, factory_return=1, customer_sale=2, customer_return=3

**Updates:** `Product.weighted_average_cost` and `Product.available_quantity`.

**Returns:** `(final_wac, final_quantity)`

---

### 1.3 Edit Logger (`edit_logger.py`)

**Purpose:** Records field-level changes for audit trail in the `Edit_Log` table.

#### `log_edit(cursor, table_name, record_id, field_name, old_value, new_value)`
Records a single field change.

#### `log_edits(cursor, table_name, record_id, changes)`
Records multiple changes from a list of `(field_name, old_value, new_value)` tuples. Only logs where `old_value != new_value`.

Both functions store the edit timestamp as `YYYY-MM-DD HH:MM:SS`.

---

## 2. Logger (`logger.py`)

### Architecture
- Creates a root logger named `"IMS"`
- Each module gets a child logger: `IMS.controller.Factory.factory_buy_controller`
- One log file per session: `logs/session_YYYY-MM-DD_HH-MM-SS.log`

### Handlers
| Handler | Level | Format |
|---------|-------|--------|
| File | DEBUG | `timestamp \| LEVEL \| module_name \| message` |
| Console | WARNING | `LEVEL \| module_name \| message` |

### Usage
```python
from logger import get_logger
logger = get_logger(__name__)

logger.info("Operation succeeded")
logger.error("Database error: %s", e, exc_info=True)
```

The `exc_info=True` parameter logs the full traceback.

---

## 3. Configuration (`config.py`)

### Settings File
Located at `Z_Files/app_config.json`. Created with defaults if not found.

### Current Settings
| Key | Default | Purpose |
|-----|---------|---------|
| `password` | `"2002"` | App password for protected pages |

### Loading Mechanism
```python
_config = _load_config()
PASSWORD = _config.get("password", _DEFAULTS["password"])
```

The config is loaded once at import time. If the JSON file is corrupted or missing, defaults are restored.

---

## 4. Shared UI Components

### 4.1 Edit Bill Popup (`view/shared/edit_bill_popup_view.py`)

**Class:** `EditBillPopupView(CTkToplevel)`

A generic popup form for editing bills. Adapts based on `bill_type`:

| Bill Type | Has is_paid? | Has reason? | Used For |
|-----------|-------------|-------------|----------|
| `'purchase'` | Yes | No | Factory purchase bills |
| `'sale'` | Yes | No | Customer sales bills |
| `'return'` | No | Yes | Factory/customer returns |

**Features:**
- Date edit (day/month/year option menus)
- Reason field (for returns only)
- Line items treeview with add/edit/delete
- Product autocomplete from a provided list
- Entry fields with `justify='right'` for Arabic text

### 4.2 Edit Payment Popup (`view/edit_payment_popup.py`)

**Class:** `EditPaymentPopupView(CTkToplevel)`

A simpler popup for editing payment records:
- Amount entry (`justify='right'`)
- Wallet selection combobox (`justify='right'`)
- Date edit

---

## 5. Report Generation

### Pattern
All report controllers follow the same pattern:
1. Accept report data (dict) in constructor
2. `generate_pdf()` method creates PDF using ReportLab
3. PDF saved to `Z_Files/reports/` folder
4. Auto-opens the generated PDF

### Arabic Text in PDFs
All report controllers use this pattern for Arabic text:
```python
import arabic_reshaper
from bidi.algorithm import get_display

def _rtl_text(text):
    reshaped = arabic_reshaper.reshape(str(text))
    return get_display(reshaped)
```

This is necessary because:
1. `arabic_reshaper` — Connects Arabic letter forms properly (initial/medial/final)
2. `python-bidi` (`get_display`) — Reorders the text for correct right-to-left rendering

### Arabic Detection (in account reports)
```python
needs_processing = any('\u0600' <= char <= '\u06FF' for char in text_str)
```
Unicode range `U+0600`–`U+06FF` covers the Arabic script block.

### Report Files

**Factory Reports:**
| Controller | Purpose | Data Includes |
|-----------|---------|---------------|
| `factory_buy_report_controller.py` | Purchase receipt | Items, totals, factory balance before/after |
| `factory_pay_report_controller.py` | Payment receipt | Amount, wallet, factory balance |
| `factory_return_report_controller.py` | Return receipt | Items, totals, factory balance |
| `account_report_controller.py` | Account statement | All transactions, running balance |

**Customer Reports:**
| Controller | Purpose | Data Includes |
|-----------|---------|---------------|
| `sales_report_controller.py` | Sales receipt | Items, totals, customer balance |
| `customer_pay_report_controller.py` | Payment receipt | Amount, wallet, customer balance |
| `customer_return_report_controller.py` | Return receipt | Items, totals, customer balance |
| `account_report_controller.py` | Account statement | All transactions, running balance |

---

## 6. Tests (`tests/`)

### Structure
```
tests/
├── __init__.py
├── conftest.py        # Shared fixtures (DB setup, sample data)
├── test_models/       # Unit tests for model classes
├── test_reports/      # Tests for PDF report generation
└── test_utils/        # Tests for utilities (cascade, WAC, edit logger)
```

### Test Configuration (`conftest.py`)
Typically sets up:
- In-memory SQLite database with the full schema
- Sample distributors, factories, customers, products
- Pre-populated transactions for testing cascade/WAC logic

---

## 7. External Dependencies

| Package | Purpose | Used In |
|---------|---------|---------|
| `customtkinter` | Modern tkinter replacement (dark themes) | All views |
| `Pillow` (PIL) | Image loading for logos | `main_view.py`, distributor views |
| `arabic_reshaper` | Arabic glyph shaping | Report controllers, `factory_buy_view.py` |
| `python-bidi` | Bidirectional text algorithm | Report controllers, `factory_buy_view.py` |
| `reportlab` | PDF generation | All report controllers |

---

## 8. Transaction Safety

All model operations that modify multiple tables use explicit transaction management:

```python
try:
    self.cursor.execute("BEGIN TRANSACTION")
    # ... multiple INSERT/UPDATE operations ...
    self.conn.commit()
    return True, result_data
except sqlite3.Error as e:
    self.conn.rollback()
    logger.error("Transaction failed: %s", e, exc_info=True)
    return False, error_message
```

This ensures atomicity — either all changes succeed or none do. The `(success, data_or_error)` tuple return pattern is used consistently across all model methods.
