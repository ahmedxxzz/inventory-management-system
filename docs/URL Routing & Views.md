# URL Routing & Views Documentation

## 1. Root URL Configuration

**File:** `ims_project/urls.py`

| Pattern       | Target                  | Purpose          |
| ------------- | ----------------------- | ---------------- |
| `admin/`      | Django admin site       | Built-in admin   |
| `""`          | `include("core.urls")`  | All app routes   |

All application URLs are served from the root `/` prefix via the `core` app.

---

## 2. Core App URL Patterns

**File:** `core/urls.py`  
**Namespace:** `core` (`app_name = "core"`)

### 2.1 Dashboard & Password

| URL Pattern       | View Function   | Name            | Method | Description                  |
| ----------------- | --------------- | --------------- | ------ | ---------------------------- |
| `/`               | `dashboard`     | `dashboard`     | GET    | Main landing page            |
| `/password/`      | `password_gate` | `password_gate` | GET/POST | Password form for protected tabs |

---

### 2.2 Distributors

| URL Pattern                       | View Function          | Name                  | Method | Description                    |
| --------------------------------- | ---------------------- | --------------------- | ------ | ------------------------------ |
| `/distributors/`                  | `distributor_list`     | `distributor_list`    | GET    | List all distributors           |
| `/distributors/add/`              | `distributor_add`      | `distributor_add`     | POST   | Create new distributor          |
| `/distributors/<int:pk>/edit/`    | `distributor_edit`     | `distributor_edit`    | POST   | Update distributor name/logo    |
| `/distributors/<int:pk>/delete/`  | `distributor_delete`   | `distributor_delete`  | POST   | Delete a distributor            |
| `/api/distributors/`              | `api_distributor_list` | `api_distributor_list`| GET    | JSON list for AJAX dropdowns    |

---

### 2.3 Wallets

| URL Pattern                    | View Function      | Name              | Method | Description                    |
| ------------------------------ | ------------------ | ----------------- | ------ | ------------------------------ |
| `/wallets/`                    | `wallet_list`      | `wallet_list`     | GET    | List all wallets                |
| `/wallets/add/`                | `wallet_add`       | `wallet_add`      | POST   | Create new wallet               |
| `/wallets/<int:pk>/edit/`      | `wallet_edit`      | `wallet_edit`     | POST   | Update wallet name/balance      |
| `/wallets/<int:pk>/delete/`    | `wallet_delete`    | `wallet_delete`   | POST   | Delete a wallet                 |
| `/api/wallets/`                | `api_wallet_list`  | `api_wallet_list` | GET    | JSON list for AJAX dropdowns    |

---

### 2.4 Extra Costs

| URL Pattern     | View Function | Name        | Method | Description                    |
| --------------- | ------------- | ----------- | ------ | ------------------------------ |
| `/costs/`       | `cost_list`   | `cost_list` | GET    | List costs + add form           |
| `/costs/add/`   | `cost_add`    | `cost_add`  | POST   | Save a new cost entry           |

---

### 2.5 Notifications

| URL Pattern                  | View Function            | Name                     | Method | Description                    |
| ---------------------------- | ------------------------ | ------------------------ | ------ | ------------------------------ |
| `/notifications/`            | `notification_list`      | `notification_list`      | GET    | List with type/distributor filters |
| `/notifications/mark-seen/`  | `notification_mark_seen` | `notification_mark_seen` | POST   | Mark all unseen as seen         |

---

### 2.6 Factory Module

#### Module Entry & Transaction Operations

| URL Pattern                              | View Function           | Name                     | Method | Description                           |
| ---------------------------------------- | ----------------------- | ------------------------ | ------ | ------------------------------------- |
| `/factory/`                              | `factory_module`        | `factory_module`         | GET    | Single-page module (`?tab=purchase\|payment\|return\|accounts`) |
| `/factory/save-purchase/`                | `factory_save_purchase` | `factory_save_purchase`  | POST   | Save purchase bill + items            |
| `/factory/save-payment/`                 | `factory_save_payment`  | `factory_save_payment`   | POST   | Save factory payment                  |
| `/factory/save-return/`                  | `factory_save_return`   | `factory_save_return`    | POST   | Save factory return + items           |

#### Account Management

| URL Pattern                              | View Function            | Name                       | Method | Description                    |
| ---------------------------------------- | ------------------------ | -------------------------- | ------ | ------------------------------ |
| `/factory/accounts/add/`                 | `factory_account_add`    | `factory_account_add`      | POST   | Create new factory account     |
| `/factory/accounts/<int:pk>/`            | `factory_account_detail` | `factory_account_detail`   | GET    | Transaction history for factory |
| `/factory/accounts/<int:pk>/edit-name/`  | `factory_edit_name`      | `factory_edit_name`        | POST   | Rename factory                 |

#### Transaction Detail / Edit / Delete

| URL Pattern                                             | View Function               | Name                          | Method | Description                    |
| ------------------------------------------------------- | --------------------------- | ----------------------------- | ------ | ------------------------------ |
| `/factory/transaction/<str:txn_type>/<int:pk>/`         | `factory_transaction_detail`| `factory_transaction_detail`  | GET    | View single transaction         |
| `/factory/transaction/<str:txn_type>/<int:pk>/edit/`    | `factory_transaction_edit`  | `factory_transaction_edit`    | POST   | Edit transaction + cascade      |
| `/factory/transaction/<str:txn_type>/<int:pk>/delete/`  | `factory_transaction_delete`| `factory_transaction_delete`  | POST   | Delete transaction + cascade    |

`txn_type` values: `purchase`, `payment`, `return`

#### Factory API

| URL Pattern                          | View Function        | Name                  | Method | Description                    |
| ------------------------------------ | -------------------- | --------------------- | ------ | ------------------------------ |
| `/api/factory/<int:pk>/balance/`     | `api_factory_balance`| `api_factory_balance` | GET    | JSON: factory balance + qty     |
| `/api/products/search/`              | `api_product_search` | `api_product_search`  | GET    | JSON: product search (`?q=&distributor_id=&factory_name=`) |

---

### 2.7 Customer Module

#### Distributor Selection & Module Entry

| URL Pattern                               | View Function                | Name                          | Method | Description                    |
| ----------------------------------------- | ---------------------------- | ----------------------------- | ------ | ------------------------------ |
| `/customer/`                              | `customer_select_distributor`| `customer_select_distributor` | GET    | Distributor card selection page |
| `/customer/<int:dist_id>/`                | `customer_module`            | `customer_module`             | GET    | Single-page module (`?tab=sales\|payment\|return\|accounts`) |

#### Transaction Operations

| URL Pattern                                       | View Function            | Name                      | Method | Description                    |
| ------------------------------------------------- | ------------------------ | ------------------------- | ------ | ------------------------------ |
| `/customer/<int:dist_id>/save-sales/`             | `customer_save_sales`    | `customer_save_sales`     | POST   | Save sales bill + items         |
| `/customer/<int:dist_id>/save-payment/`           | `customer_save_payment`  | `customer_save_payment`   | POST   | Save customer payment           |
| `/customer/<int:dist_id>/save-return/`            | `customer_save_return`   | `customer_save_return`    | POST   | Save customer return + items    |

#### Account Management

| URL Pattern                                                   | View Function             | Name                       | Method | Description                    |
| ------------------------------------------------------------- | ------------------------- | -------------------------- | ------ | ------------------------------ |
| `/customer/<int:dist_id>/accounts/add/`                       | `customer_account_add`    | `customer_account_add`     | POST   | Create new customer account     |
| `/customer/<int:dist_id>/accounts/<int:pk>/`                  | `customer_account_detail` | `customer_account_detail`  | GET    | Transaction history for customer |
| `/customer/<int:dist_id>/accounts/<int:pk>/edit-name/`        | `customer_edit_name`      | `customer_edit_name`       | POST   | Rename customer                 |

#### Transaction Detail / Edit / Delete

| URL Pattern                                                     | View Function                | Name                           | Method | Description                    |
| --------------------------------------------------------------- | ---------------------------- | ------------------------------ | ------ | ------------------------------ |
| `/customer/transaction/<str:txn_type>/<int:pk>/`                | `customer_transaction_detail`| `customer_transaction_detail`  | GET    | View single transaction         |
| `/customer/transaction/<str:txn_type>/<int:pk>/edit/`           | `customer_transaction_edit`  | `customer_transaction_edit`    | POST   | Edit transaction + cascade      |
| `/customer/transaction/<str:txn_type>/<int:pk>/delete/`         | `customer_transaction_delete`| `customer_transaction_delete`  | POST   | Delete transaction + cascade    |

`txn_type` values: `sales`, `payment`, `return`

#### Customer API

| URL Pattern                                                      | View Function         | Name                   | Method | Description                    |
| ---------------------------------------------------------------- | --------------------- | ---------------------- | ------ | ------------------------------ |
| `/api/customer/<int:cust_id>/distributor/<int:dist_id>/balance/` | `api_customer_balance`| `api_customer_balance` | GET    | JSON: customer-distributor balance |

---

### 2.8 Inventory Module

| URL Pattern      | View Function      | Name              | Method | Description                    |
| ---------------- | ------------------ | ----------------- | ------ | ------------------------------ |
| `/inventory/`    | `inventory_module` | `inventory_module`| GET    | Single-page module (`?tab=all\|<dist_id>\|dashboard`) |

**Tab values:**
- `all` — All products across all distributors
- `<dist_id>` (integer) — Products for a specific distributor
- `dashboard` — Analytics: top products + profit summary (password-protected)

**Dashboard query params:** `?period=شهريا&distributor=الجميع`

---

### 2.9 PDF Report Downloads

#### Factory Reports

| URL Pattern                                         | View Function          | Name                   | Description                  |
| --------------------------------------------------- | ---------------------- | ---------------------- | ---------------------------- |
| `/factory/transaction/purchase/<int:pk>/pdf/`       | `factory_purchase_pdf` | `factory_purchase_pdf` | Purchase bill receipt PDF     |
| `/factory/transaction/payment/<int:pk>/pdf/`        | `factory_payment_pdf`  | `factory_payment_pdf`  | Payment receipt PDF           |
| `/factory/transaction/return/<int:pk>/pdf/`         | `factory_return_pdf`   | `factory_return_pdf`   | Return receipt PDF            |
| `/factory/accounts/<int:pk>/statement/`             | `factory_statement_pdf`| `factory_statement_pdf`| Full account statement PDF    |

#### Customer Reports

| URL Pattern                                                       | View Function           | Name                    | Description                  |
| ----------------------------------------------------------------- | ----------------------- | ----------------------- | ---------------------------- |
| `/customer/transaction/sales/<int:pk>/pdf/`                       | `customer_sales_pdf`    | `customer_sales_pdf`    | Sales bill receipt PDF        |
| `/customer/transaction/payment/<int:pk>/pdf/`                     | `customer_payment_pdf`  | `customer_payment_pdf`  | Payment receipt PDF           |
| `/customer/transaction/return/<int:pk>/pdf/`                      | `customer_return_pdf`   | `customer_return_pdf`   | Return receipt PDF            |
| `/customer/<int:dist_id>/accounts/<int:pk>/statement/`            | `customer_statement_pdf`| `customer_statement_pdf`| Full account statement PDF    |

---

## 3. View Function Summary

### 3.1 Dashboard (`core/views/dashboard.py`)

**`dashboard(request)`** — Renders the main landing page. Passes unseen notification count and all distributors (for sidebar navigation) to the template.

---

### 3.2 Password Gate (`core/views/password_views.py`)

**`password_gate(request)`** — GET renders the password form. POST verifies the entered password against `settings.IMS_PASSWORD`. On success, sets `request.session["ims_unlocked"] = True` and redirects to the URL stored in `request.session["ims_next"]`.

---

### 3.3 Factory Views (`core/views/factory_views.py`)

| Function                     | Description                                                |
| ---------------------------- | ---------------------------------------------------------- |
| `factory_module`             | Single-page module with 4 tabs; provides context per tab    |
| `factory_save_purchase`      | Parses JSON items, creates bill + items, updates WAC/qty    |
| `factory_save_payment`       | Creates payment, deducts from wallet and factory balance     |
| `factory_save_return`        | Creates return + items, decrements product stock             |
| `factory_account_add`        | Creates a new Factory record                                 |
| `factory_account_detail`     | Builds unified transaction list sorted by date               |
| `factory_edit_name`          | Renames factory + logs edit                                  |
| `factory_transaction_detail` | Dispatches to purchase/payment/return detail view            |
| `factory_transaction_edit`   | Dispatches to `_edit_purchase`/`_edit_payment`/`_edit_return`|
| `factory_transaction_delete` | Deletes transaction, cascades balances + recalculates WAC    |
| `api_factory_balance`        | JSON response with current balance and quantity              |
| `api_product_search`         | Product search with optional distributor/factory filters     |

---

### 3.4 Customer Views (`core/views/customer_views.py`)

| Function                       | Description                                                |
| ------------------------------ | ---------------------------------------------------------- |
| `customer_select_distributor`  | Shows distributor cards as gatekeeper to customer module     |
| `customer_module`              | Single-page module with 4 tabs scoped to a distributor       |
| `customer_save_sales`          | Parses JSON items, validates stock, creates bill + items     |
| `customer_save_payment`        | Creates payment, adjusts account balance + wallet            |
| `customer_save_return`         | Creates return + items, validates prior purchase, adds stock  |
| `customer_account_add`         | Creates Customer (if new) + CustomerDistributorAccount       |
| `customer_account_detail`      | Builds unified transaction list for customer+distributor     |
| `customer_edit_name`           | Renames customer + logs edit                                 |
| `customer_transaction_detail`  | Dispatches to sales/payment/return detail view               |
| `customer_transaction_edit`    | Dispatches to `_edit_sales`/`_edit_customer_payment`/`_edit_customer_return` |
| `customer_transaction_delete`  | Deletes transaction, cascades balances + recalculates WAC    |
| `api_customer_balance`         | JSON response with account balance and quantity              |

---

### 3.5 Inventory Views (`core/views/inventory_views.py`)

| Function           | Description                                                |
| ------------------ | ---------------------------------------------------------- |
| `inventory_module` | Single-page with dynamic tabs: all products / per-distributor / dashboard |

**Internal helpers:**
- `_get_start_date(period)` — Computes period start date from Arabic period name
- `_get_product_sales_by_period(period, dist_name)` — Top products by qty sold
- `_get_profit(period, dist_name)` — Financial summary (purchases, sales, costs, total)

---

### 3.6 Distributor Views (`core/views/distributor_views.py`)

Full CRUD for distributors with logo upload support. Logos are stored in `Z_Files/images/` with UUID filenames.

---

### 3.7 Wallet Views (`core/views/wallet_views.py`)

Full CRUD for wallets. Balance is editable directly.

---

### 3.8 Extra Costs Views (`core/views/extra_costs_views.py`)

List + add form. Adding a cost validates wallet has sufficient balance and deducts from it.

---

### 3.9 Notification Views (`core/views/notification_views.py`)

List with optional filtering by `type` and `distributor`. Mark-seen bulk updates all unseen notifications.

---

### 3.10 Report Views (`core/views/report_views.py`)

Thin wrappers that fetch model data and pass it to the report generators in `core/reports/`. Returns `HttpResponse` with `content_type="application/pdf"` and inline disposition.
