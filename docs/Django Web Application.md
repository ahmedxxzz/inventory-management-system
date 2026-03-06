# Django Web Application — Technical Documentation

## 1. Overview

The **Inventory Management System (IMS) V3** has been migrated from a desktop application (CustomTkinter + SQLite3) to a **Django web application** with Bootstrap 5 RTL. The system manages inventory, factory purchases, customer sales, payments, returns, wallets, costs, and notifications — all in Arabic.

| Component | Technology |
|---|---|
| Backend Framework | Django 4.2 LTS |
| Language | Python 3.11 |
| Database | SQLite3 |
| Frontend | Bootstrap 5.3 RTL + Bootstrap Icons 1.11.3 |
| Theme | Dark theme with Cairo font |
| PDF Reports | ReportLab + arabic_reshaper + python-bidi |
| Architecture | MTV (Model → Template → View) — Django's variant of MVC |

---

## 2. Project Structure

```
Inventory Management System V3/
├── manage.py                       # Django management script
├── db.sqlite3                      # SQLite database
├── ims_project/                    # Django project config
│   ├── settings.py                 # Settings (DB, auth, IMS password, message tags)
│   ├── urls.py                     # Root URL config → includes core.urls
│   └── wsgi.py
│
├── core/                           # Main Django app
│   ├── models.py                   # All 16 database models
│   ├── urls.py                     # 50+ URL patterns
│   ├── views/                      # View modules (one per domain)
│   │   ├── dashboard.py            # Home dashboard
│   │   ├── factory_views.py        # Factory module (purchase/payment/return/accounts)
│   │   ├── customer_views.py       # Customer module (sales/payment/return/accounts)
│   │   ├── inventory_views.py      # Inventory module (stock details/analytics dashboard)
│   │   ├── distributor_views.py    # CRUD for distributors
│   │   ├── wallet_views.py         # CRUD for wallets
│   │   ├── extra_costs_views.py    # Cost recording
│   │   ├── notification_views.py   # Notification list + mark-seen
│   │   ├── password_views.py       # Password gate for protected tabs
│   │   └── report_views.py         # PDF report download endpoints
│   │
│   ├── services/                   # Business logic services
│   │   ├── balance_cascade.py      # Recalculates ledger balances after edits/deletes
│   │   ├── wac_recalculator.py     # Recalculates Weighted Average Cost for products
│   │   ├── edit_logger.py          # Audit logging for field-level changes
│   │   └── notification_service.py # Generates system notifications
│   │
│   ├── reports/                    # PDF generation modules
│   │   ├── pdf_utils.py            # Shared: fonts, styles, table builders, logos
│   │   ├── factory_reports.py      # Factory: purchase, payment, return, statement PDFs
│   │   └── customer_reports.py     # Customer: sales, payment, return, statement PDFs
│   │
│   ├── templates/core/             # HTML templates
│   │   ├── base.html               # Master layout (sidebar, navbar, CSS, JS)
│   │   ├── dashboard.html          # Home dashboard
│   │   ├── password_gate.html      # Password entry form
│   │   ├── distributor_list.html   # Distributor CRUD page
│   │   ├── wallet_list.html        # Wallet CRUD page
│   │   ├── cost_list.html          # Costs list + add form
│   │   ├── notification_list.html  # Notifications with filters
│   │   ├── factory/                # Factory module templates
│   │   │   ├── module.html         # Tab container (purchase/payment/return/accounts)
│   │   │   ├── _tab_purchase.html  # Purchase bill form
│   │   │   ├── _tab_payment.html   # Payment form
│   │   │   ├── _tab_return.html    # Return form
│   │   │   ├── _tab_accounts.html  # Factory accounts list
│   │   │   ├── account_detail.html # Single factory ledger
│   │   │   └── transaction_detail.html # View/edit/delete transaction
│   │   ├── customer/               # Customer module templates
│   │   │   ├── select_distributor.html # Distributor selection cards
│   │   │   ├── module.html         # Tab container (sales/payment/return/accounts)
│   │   │   ├── _tab_sales.html     # Sales bill form
│   │   │   ├── _tab_payment.html   # Payment form
│   │   │   ├── _tab_return.html    # Return form
│   │   │   ├── _tab_accounts.html  # Customer accounts list
│   │   │   ├── account_detail.html # Single customer ledger
│   │   │   └── transaction_detail.html # View/edit/delete transaction
│   │   └── inventory/              # Inventory module templates
│   │       ├── module.html         # Tab container (all/per-distributor/dashboard)
│   │       ├── _tab_details.html   # Product stock table
│   │       ├── _tab_dashboard.html # Analytics dashboard
│   │       └── _dashboard_charts.html # Chart rendering (JS)
│   │
│   └── tests/                      # Test suite (125 tests)
│       ├── test_models.py          # Model creation and constraints
│       ├── test_factory_views.py   # Factory module integration tests
│       ├── test_customer_views.py  # Customer module integration tests
│       ├── test_balance_cascade.py # Balance cascade service tests
│       ├── test_wac_recalculator.py# WAC recalculation tests
│       ├── test_edit_logger.py     # Audit log tests
│       ├── test_notifications.py   # Notification service tests
│       ├── test_pdf_reports.py     # PDF generation tests
│       └── test_report_views.py    # Report endpoint tests
│
├── docs/                           # Documentation (this folder)
├── src/                            # Original desktop app source (reference only)
└── Z_Files/                        # Static assets (images, report files)
    └── images/
        └── Golden_Rose.png         # Default company logo for PDFs
```

---

## 3. Database Models

All models are defined in `core/models.py`. The database uses **legacy table names** (matching the original SQLite schema) via `db_table` Meta option.

### 3.1 Core Entity Models

| Model | Table Name | Description |
|---|---|---|
| `Distributor` | `Distributor` | Brand/product line. Has `name` and optional `logo_path` |
| `Wallet` | `Wallets` | Cash wallet with `current_balance` (DecimalField) |
| `Factory` | `Factories` | Supplier with `current_balance`, `current_quantity`, `last_purchase_date` |
| `Customer` | `Customer` | Customer entity with `name` |
| `Product` | `Product` | Product with `weighted_average_cost`, `selling_price`, `available_quantity`, `low_stock_threshold`. FK → `Distributor` |
| `CustomerDistributorAccount` | `Customer_Distributor_Accounts` | Per-distributor customer balance. Composite FK → `Customer` + `Distributor`. Has `current_balance`, `current_quantity`, `last_payment_date` |

### 3.2 Factory Transaction Models

| Model | Table Name | Description |
|---|---|---|
| `FactoryPurchaseBill` | `Factory_Purchases_Bills` | Purchase invoice. Ledger fields: `balance_before`, `balance_after`. FK → `Factory` |
| `FactoryPurchaseBillItem` | `Factory_Purchases_Bill_Items` | Line item: `quantity`, `price_per_item`, `discount_per_item`. FK → `Bill` + `Product` |
| `FactoryPay` | `Factory_Pays` | Payment to factory. Ledger fields. FK → `Factory` + `Wallet` |
| `FactoryReturn` | `Factory_Returns` | Product return. Ledger fields + `reason`. FK → `Factory` |
| `FactoryReturnItem` | `Factory_Return_Items` | Return line: `quantity`, `price_at_return`. FK → `FactoryReturn` + `Product` |

### 3.3 Customer Transaction Models

| Model | Table Name | Description |
|---|---|---|
| `CustomerSalesBill` | `Customer_Sales_Bills` | Sales invoice. Ledger fields. FK → `Customer` + `Distributor` |
| `CustomerSalesBillItem` | `Customer_Sales_Bill_Items` | Sales line: `quantity`, `price_per_item`, `discount_per_item`. FK → `Bill` + `Product` |
| `CustomerPay` | `Customer_Pays` | Payment from customer. Ledger fields. FK → `Customer` + `Distributor` + `Wallet` |
| `CustomerReturn` | `Customer_Returns` | Return from customer. Ledger fields + `reason`. FK → `Customer` + `Distributor` |
| `CustomerReturnItem` | `Customer_Return_Items` | Return line: `quantity`, `price_at_return`. FK → `CustomerReturn` + `Product` |

### 3.4 Supporting Models

| Model | Table Name | Description |
|---|---|---|
| `Cost` | `Costs` | Operational expense: `amount`, `date`, `description`. FK → `Wallet` |
| `Notification` | `Notifications` | System alert: `message`, `status` (unseen/seen), `type` (low_stock/stale_factory/late_payment/general), `reference_id` |
| `EditLog` | `Edit_Log` | Audit trail: `table_name`, `record_id`, `field_name`, `old_value`, `new_value`, `edit_date` |

### 3.5 Ledger Pattern

All transaction models follow the **ledger pattern**: each record stores `balance_before` and `balance_after` to provide a complete audit trail. The `balance_cascade` service recalculates these after edits or deletes.

```
balance_before: Factory/Account balance at time of transaction
balance_after:  balance_before + delta (varies by transaction type)
```

---

## 4. URL Structure

All URLs are namespaced under `core:`. Root URL config includes `core.urls` at `/`.

### Dashboard & Auth
| URL | Name | Method | View |
|---|---|---|---|
| `/` | `dashboard` | GET | `dashboard.dashboard` |
| `/password/` | `password_gate` | GET/POST | `password_views.password_gate` |

### Distributors
| URL | Name | Method | View |
|---|---|---|---|
| `/distributors/` | `distributor_list` | GET | `distributor_views.distributor_list` |
| `/distributors/add/` | `distributor_add` | POST | `distributor_views.distributor_add` |
| `/distributors/<pk>/edit/` | `distributor_edit` | POST | `distributor_views.distributor_edit` |
| `/distributors/<pk>/delete/` | `distributor_delete` | POST | `distributor_views.distributor_delete` |
| `/api/distributors/` | `api_distributor_list` | GET | JSON list for autocomplete |

### Wallets
| URL | Name | Method | View |
|---|---|---|---|
| `/wallets/` | `wallet_list` | GET | `wallet_views.wallet_list` |
| `/wallets/add/` | `wallet_add` | POST | `wallet_views.wallet_add` |
| `/wallets/<pk>/edit/` | `wallet_edit` | POST | `wallet_views.wallet_edit` |
| `/wallets/<pk>/delete/` | `wallet_delete` | POST | `wallet_views.wallet_delete` |
| `/api/wallets/` | `api_wallet_list` | GET | JSON list for forms |

### Extra Costs
| URL | Name | Method | View |
|---|---|---|---|
| `/costs/` | `cost_list` | GET | `extra_costs_views.cost_list` |
| `/costs/add/` | `cost_add` | POST | `extra_costs_views.cost_add` |

### Notifications
| URL | Name | Method | View |
|---|---|---|---|
| `/notifications/` | `notification_list` | GET | `notification_views.notification_list` |
| `/notifications/mark-seen/` | `notification_mark_seen` | POST | `notification_views.notification_mark_seen` |

### Factory Module
| URL | Name | Method | View |
|---|---|---|---|
| `/factory/` | `factory_module` | GET | Main entry: `?tab=purchase\|payment\|return\|accounts` |
| `/factory/save-purchase/` | `factory_save_purchase` | POST | Save purchase bill + items |
| `/factory/save-payment/` | `factory_save_payment` | POST | Save payment to factory |
| `/factory/save-return/` | `factory_save_return` | POST | Save return to factory |
| `/factory/accounts/add/` | `factory_account_add` | POST | Create new factory |
| `/factory/accounts/<pk>/` | `factory_account_detail` | GET | Factory ledger page |
| `/factory/accounts/<pk>/edit-name/` | `factory_edit_name` | POST | Rename factory |
| `/factory/transaction/<type>/<pk>/` | `factory_transaction_detail` | GET | View single transaction |
| `/factory/transaction/<type>/<pk>/edit/` | `factory_transaction_edit` | POST | Edit transaction |
| `/factory/transaction/<type>/<pk>/delete/` | `factory_transaction_delete` | POST | Delete transaction |
| `/api/factory/<pk>/balance/` | `api_factory_balance` | GET | JSON: current balance |
| `/api/products/search/` | `api_product_search` | GET | JSON: product name autocomplete |

### Customer Module
| URL | Name | Method | View |
|---|---|---|---|
| `/customer/` | `customer_select_distributor` | GET | Distributor card selection |
| `/customer/<dist_id>/` | `customer_module` | GET | Main entry: `?tab=sales\|payment\|return\|accounts` |
| `/customer/<dist_id>/save-sales/` | `customer_save_sales` | POST | Save sales bill |
| `/customer/<dist_id>/save-payment/` | `customer_save_payment` | POST | Save payment from customer |
| `/customer/<dist_id>/save-return/` | `customer_save_return` | POST | Save return from customer |
| `/customer/<dist_id>/accounts/add/` | `customer_account_add` | POST | Create new customer account |
| `/customer/<dist_id>/accounts/<pk>/` | `customer_account_detail` | GET | Customer ledger page |
| `/customer/<dist_id>/accounts/<pk>/edit-name/` | `customer_edit_name` | POST | Rename customer |
| `/customer/transaction/<type>/<pk>/` | `customer_transaction_detail` | GET | View single transaction |
| `/customer/transaction/<type>/<pk>/edit/` | `customer_transaction_edit` | POST | Edit transaction |
| `/customer/transaction/<type>/<pk>/delete/` | `customer_transaction_delete` | POST | Delete transaction |
| `/api/customer/<cust_id>/distributor/<dist_id>/balance/` | `api_customer_balance` | GET | JSON: account balance |

### Inventory Module
| URL | Name | Method | View |
|---|---|---|---|
| `/inventory/` | `inventory_module` | GET | `?tab=all\|<dist_id>\|dashboard` |

### PDF Reports
| URL | Name | Method |
|---|---|---|
| `/factory/transaction/purchase/<pk>/pdf/` | `factory_purchase_pdf` | GET |
| `/factory/transaction/payment/<pk>/pdf/` | `factory_payment_pdf` | GET |
| `/factory/transaction/return/<pk>/pdf/` | `factory_return_pdf` | GET |
| `/factory/accounts/<pk>/statement/` | `factory_statement_pdf` | GET |
| `/customer/transaction/sales/<pk>/pdf/` | `customer_sales_pdf` | GET |
| `/customer/transaction/payment/<pk>/pdf/` | `customer_payment_pdf` | GET |
| `/customer/transaction/return/<pk>/pdf/` | `customer_return_pdf` | GET |
| `/customer/<dist_id>/accounts/<pk>/statement/` | `customer_statement_pdf` | GET |

---

## 5. Views Architecture

### 5.1 Module Pattern

Both **Factory** and **Customer** modules use a **single-page multi-tab** pattern:

1. A single `*_module()` view function handles the GET for all tabs
2. Query parameter `?tab=<tab_name>` determines which tab to load
3. Each tab has its own partial template (`_tab_*.html`) included by the module template
4. All POST operations go to **dedicated URL endpoints** (not the module view)
5. After POST, a helper function redirects back to the module with `?tab=<tab>` preserved

```python
# Example: Factory redirect helper
def _factory_redirect(tab="purchase"):
    return redirect(f"{reverse('core:factory_module')}?tab={tab}")

# Example: Customer redirect helper
def _customer_redirect(dist_id, tab="sales"):
    return redirect(f"{reverse('core:customer_module', args=[dist_id])}?tab={tab}")
```

### 5.2 Transaction Handling

All transaction-saving views follow this pattern:

1. `@require_POST` — only accept POST requests
2. `@transaction.atomic` — wrap entire operation in a database transaction
3. Validate inputs → redirect with error message on failure
4. `select_for_update()` on the entity being modified (Factory / CustomerDistributorAccount)
5. Calculate amounts with `Decimal` precision
6. Create the transaction record with ledger snapshots (`balance_before` / `balance_after`)
7. Update entity balance and related product quantities
8. Redirect with success message

### 5.3 Transaction Edit/Delete

Editing or deleting a transaction triggers:

1. `log_edits()` — records all field changes to the `EditLog` table
2. `cascade_factory_balances()` or `cascade_customer_balances()` — replays all transactions chronologically to recalculate every `balance_before` / `balance_after` value
3. `recalculate_product_wac_and_quantity()` — replays all inventory events to recompute weighted average cost and available quantity

---

## 6. Services Layer

### 6.1 Balance Cascade (`balance_cascade.py`)

**Purpose:** After any transaction insert/update/delete, ensures all ledger snapshots are consistent.

**Functions:**
- `cascade_factory_balances(factory_id)` — Replays all factory transactions (purchases, payments, returns) chronologically. Rewrites `balance_before` / `balance_after` on every record. Updates `Factory.current_balance`, `current_quantity`, and `last_purchase_date`.
- `cascade_customer_balances(customer_id, distributor_id)` — Same for customer transactions (sales, payments, returns). Updates `CustomerDistributorAccount.current_balance`, `current_quantity`, and `last_payment_date`.

**Must be called inside `transaction.atomic()`.**

### 6.2 WAC Recalculator (`wac_recalculator.py`)

**Purpose:** Recomputes a product's weighted average cost and available quantity by replaying all inventory events.

**Function:** `recalculate_product_wac_and_quantity(product_id)`

**Events considered:**

| Event | Quantity Effect | WAC Effect |
|---|---|---|
| Factory purchase | +qty | Recalculated |
| Factory return | −qty | Unchanged |
| Customer sale | −qty | Unchanged |
| Customer return | +qty | Unchanged |

**WAC Formula (on purchase):**
$$WAC = \frac{(existing\_qty \times old\_WAC) + (new\_qty \times net\_price)}{existing\_qty + new\_qty}$$

### 6.3 Edit Logger (`edit_logger.py`)

**Purpose:** Audit trail for field-level changes.

**Function:** `log_edits(table_name, record_id, changes)` — `changes` is a list of `(field_name, old_value, new_value)` tuples. Only records where `old_value != new_value`.

### 6.4 Notification Service (`notification_service.py`)

**Purpose:** Generates system alerts.

**Function:** `generate_all_notifications()` — Runs three checks:

| Check | Condition | Notification Type |
|---|---|---|
| Stale factories | No purchase in > 7 days | `stale_factory` |
| Late payments | No customer payment in > 30 days, balance > 0 | `late_payment` |
| Low stock | Product `available_quantity` < `low_stock_threshold` | `low_stock` |

Notifications are idempotent — existing unseen notifications for the same entity are not duplicated.

---

## 7. Password Protection System

The app uses a **single shared password** (configured in `settings.py` as `IMS_PASSWORD`) for protecting sensitive tabs:

- **Factory → Accounts** tab
- **Customer → Accounts** tab
- **Inventory → Dashboard** tab

### 7.1 How It Works

The system uses two session keys:

| Session Key | Purpose |
|---|---|
| `ims_unlocked` | One-time flag set by password gate upon successful authentication |
| `ims_protected_tab` | Persistent flag storing which protected tab the user is currently in |

**Flow:**

1. User navigates to a protected tab (e.g., `?tab=accounts`)
2. View checks: `ims_unlocked` is True OR `ims_protected_tab` matches the current tab key?
3. If neither → store `ims_next` (the target URL) in session → redirect to `/password/`
4. User enters password → if correct → `ims_unlocked = True` → redirect to `ims_next`
5. Protected tab view: consume `ims_unlocked` flag, set `ims_protected_tab` = tab key
6. All subsequent requests within that tab pass because `ims_protected_tab` matches
7. Navigating to any **non-protected** tab clears `ims_protected_tab`

**Tab Keys:**

| Protected Tab | Key Value |
|---|---|
| Factory Accounts | `factory_accounts` |
| Customer Accounts (dist X) | `customer_accounts_<dist_id>` |
| Inventory Dashboard | `inventory_dashboard` |

**Result:** Password is asked once per tab entry. Operations within the tab (CRUD, detail pages, back navigation) do not re-prompt for password.

---

## 8. PDF Report System

### 8.1 Architecture

```
report_views.py          →  Fetches data from DB
    ↓
customer_reports.py      →  Builds PDF elements (Flowables)
factory_reports.py
    ↓
pdf_utils.py             →  Shared utilities (fonts, styles, table builders)
    ↓
ReportLab                →  Renders PDF bytes
```

### 8.2 Arabic Text Handling

All text goes through a two-step pipeline:

1. **arabic_reshaper** — Connects Arabic letter forms (initial/medial/final)
2. **python-bidi** — Applies the Unicode bidirectional algorithm for correct RTL rendering

```python
def reshape(text):
    reshaped = arabic_reshaper.reshape(str(text))
    return get_display(reshaped)
```

### 8.3 Font Registration

Uses Windows system fonts: `arial.ttf` (regular) and `arialbd.ttf` (bold). Registration is idempotent via `_FONT_REGISTERED` flag.

### 8.4 Logo Handling

**Factory reports:** Use `Golden_Rose.png` (company logo) via `build_logo()`.

**Customer reports:** Use distributor-specific logo via `build_distributor_logo(distributor.logo_path)`:
- If the distributor has a valid `logo_path` pointing to an existing file → uses that image (30×30mm)
- Otherwise → falls back to `Golden_Rose.png` via `build_logo()`

### 8.5 Report Types

| Report | Function | Page Size | Logo |
|---|---|---|---|
| Factory Purchase | `generate_purchase_pdf(bill, items)` | Letter | Company |
| Factory Payment | `generate_payment_pdf(pay)` | Letter | Company |
| Factory Return | `generate_return_pdf(ret, items)` | Letter | Company |
| Factory Statement | `generate_statement_pdf(factory, txns, paid_total)` | A4 | None |
| Customer Sales | `generate_sales_pdf(bill, items, distributor)` | Letter | Distributor |
| Customer Payment | `generate_payment_pdf(pay, distributor)` | Letter | Distributor |
| Customer Return | `generate_return_pdf(ret, items, distributor)` | Letter | Distributor |
| Customer Statement | `generate_statement_pdf(customer, dist, account, txns, paid_total)` | A4 | None |

### 8.6 Table Styles

| Style Function | Usage | Header Color |
|---|---|---|
| `invoice_table()` | Purchase/sales/return receipts | Blue #4F81BD |
| `payment_table()` | Payment receipts | Light blue RGB(200,220,255) |
| `summary_table()` | Footer summary blocks | Light grey |
| `styled_table()` | Dark-themed tables (legacy) | Dark #343a40 |

---

## 9. Frontend Architecture

### 9.1 Base Template (`base.html`)

The master template provides:

- **Sidebar navigation** — Links to all modules (Dashboard, Factory, Customer, Inventory, Distributors, Wallets, Costs, Notifications)
- **Responsive layout** — Sidebar collapses on mobile
- **Dark theme CSS** — Custom properties:
  - `--bg-primary: #0f172a`, `--bg-secondary: #1e293b`
  - `--accent: #f59e0b`, `--text-primary: #f1f5f9`
- **Flash messages** — `{% for msg in messages %}` renders Bootstrap alerts
- **Bootstrap 5.3 RTL** CDN + Cairo Google Font

### 9.2 Module Templates

Each module uses a **tab-based layout**:

```html
{# module.html #}
{% extends "core/base.html" %}
{% block content %}
  <ul class="nav nav-tabs">
    {% for t in tabs %}
    <li class="nav-item">
      <a class="nav-link {% if active_tab == t %}active{% endif %}"
         href="?tab={{ t }}">{{ t }}</a>
    </li>
    {% endfor %}
  </ul>
  <div class="tab-content">
    {% if active_tab == "purchase" %}
      {% include "core/factory/_tab_purchase.html" %}
    {% elif active_tab == "payment" %}
      ...
    {% endif %}
  </div>
{% endblock %}
```

### 9.3 Invoice Form Pattern

Purchase, sales, and return forms use a **client-side items array** pattern:

1. User fills product details → clicks "Add" → item pushed to JavaScript array
2. Table re-rendered from array → hidden `<input>` updated with JSON of items
3. On form submit → items JSON + metadata (factory/customer ID, date) sent as POST
4. Server parses JSON → validates → creates bill + items in atomic transaction

**Select lock/unlock:** When items are added, the entity select (factory/customer) is disabled to prevent switching mid-invoice. Re-enabled on clear/cancel or automatically before form submission.

### 9.4 Message Framework

Django messages map to Bootstrap alert classes via `MESSAGE_TAGS` in settings:

| `messages.success()` | → `alert-success` (green) |
|---|---|
| `messages.error()` | → `alert-danger` (red) |
| `messages.warning()` | → `alert-warning` (yellow) |
| `messages.info()` | → `alert-info` (blue) |

---

## 10. Configuration

### Key Settings (`ims_project/settings.py`)

| Setting | Value | Purpose |
|---|---|---|
| `IMS_PASSWORD` | `"2002"` | Password for protected tabs |
| `LANGUAGE_CODE` | `"ar"` | Arabic locale |
| `TIME_ZONE` | `"Africa/Cairo"` | Cairo timezone |
| `USE_TZ` | `False` | Naive datetime (no timezone conversion) |
| `MESSAGE_TAGS` | `{ERROR: "danger"}` | Maps Django `error` to Bootstrap `danger` |
| `DEBUG` | `True` | Development mode |

---

## 11. Test Suite

125 tests across 9 test modules, run with `python manage.py test`.

| Test File | Tests | Covers |
|---|---|---|
| `test_models.py` | Model creation, constraints, `__str__`, unique_together |
| `test_factory_views.py` | Factory CRUD, purchase/payment/return flows, edit/delete with cascade |
| `test_customer_views.py` | Customer CRUD, sales/payment/return flows, edit/delete with cascade |
| `test_balance_cascade.py` | Balance replay after insert/update/delete transactions |
| `test_wac_recalculator.py` | WAC recalculation for products with mixed events |
| `test_edit_logger.py` | Audit log recording, skip-if-unchanged logic |
| `test_notifications.py` | Stale factory, late payment, low stock checks |
| `test_pdf_reports.py` | PDF generation produces non-empty bytes |
| `test_report_views.py` | Report endpoints return 200 with PDF content |

---

## 12. Data Flow Diagrams

### 12.1 Factory Purchase

```
User → POST /factory/save-purchase/
  ├─ Parse items JSON
  ├─ select_for_update(Factory)
  ├─ Calculate total_amount (Decimal)
  ├─ Record balance_before / balance_after
  ├─ Create FactoryPurchaseBill
  ├─ For each item:
  │   ├─ Get or create Product (with Distributor)
  │   ├─ Create FactoryPurchaseBillItem
  │   ├─ Update Product.available_quantity (+)
  │   └─ Recalculate Product.weighted_average_cost
  ├─ Update Factory.current_balance (if not is_paid)
  ├─ Update Factory.current_quantity
  ├─ Update Factory.last_purchase_date
  └─ Redirect → /factory/?tab=purchase (with success message)
```

### 12.2 Customer Sale

```
User → POST /customer/<dist_id>/save-sales/
  ├─ Parse items JSON
  ├─ select_for_update(CustomerDistributorAccount)
  ├─ Validate product stock availability
  ├─ Calculate total_amount with discounts
  ├─ Record balance_before / balance_after
  ├─ Create CustomerSalesBill
  ├─ For each item:
  │   ├─ Create CustomerSalesBillItem
  │   └─ Update Product.available_quantity (-)
  ├─ Update Account.current_balance (if not is_paid)
  ├─ Update Account.current_quantity
  └─ Redirect → /customer/<dist_id>/?tab=sales (with success message)
```

### 12.3 Transaction Edit

```
User → POST /factory/transaction/<type>/<pk>/edit/
  ├─ @transaction.atomic
  ├─ Load original values
  ├─ Detect changed fields
  ├─ log_edits() → EditLog records
  ├─ Update the transaction record
  ├─ cascade_factory_balances(factory_id)
  │   └─ Replays ALL transactions → rewrites ALL balance_before/after
  ├─ recalculate_product_wac_and_quantity(product_id)
  │   └─ Replays ALL inventory events → recomputes WAC + qty
  └─ Redirect → /factory/?tab=accounts (with success message)
```

---

## 13. Migration from Desktop

### Key Architectural Differences

| Aspect | Desktop (src/) | Django (core/) |
|---|---|---|
| Architecture | MVC (Controller-centric) | MTV (View functions + templates) |
| Database | Raw SQL via `sqlite3` | Django ORM with models |
| UI Framework | CustomTkinter (desktop widgets) | Bootstrap 5 RTL (HTML/CSS/JS) |
| Transactions | Manual `conn.execute()` + `commit()` | `@transaction.atomic` decorator |
| Navigation | Tkinter frame switching | URL routing with `?tab=` parameters |
| PDF Generation | ReportLab (in controllers) | ReportLab (in services/reports/) |
| Password | Toplevel dialog | Session-based password gate |
| Threading | Background thread for notifications | Synchronous views |

### Preserved Features

- All 16 database tables with same schema (via `db_table`)
- Ledger pattern (balance_before / balance_after)
- Weighted Average Cost calculation
- Balance cascade on edit/delete
- PDF report layouts matching desktop pixel-for-pixel
- Arabic RTL UI with same font / color scheme
- Password protection for sensitive tabs
- Notification system (low stock, stale factory, late payment)
- Edit audit log
