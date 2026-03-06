# System Architecture Documentation

## 1. Overview

The **Inventory Management System V3 (Elbahgy لادارة المخازن)** is a comprehensive web application for managing inventory, sales, purchases, and financial operations. Originally a desktop CustomTkinter application, it has been migrated to a **Django 4.2** web application while preserving all business logic and data structures.

The system follows Django's **MTV (Model-Template-View)** pattern with a dedicated **service layer** for complex business logic (balance cascading, WAC recalculation, audit logging, and automated notifications).

---

## 2. Technology Stack

| Component            | Technology                                      |
| -------------------- | ----------------------------------------------- |
| Language             | Python 3.x                                      |
| Web Framework        | Django 4.2                                       |
| Database             | SQLite3 (`db.sqlite3`)                           |
| Template Engine      | Django Templates (HTML + Bootstrap)              |
| PDF Generation       | ReportLab                                        |
| Arabic Text Support  | arabic-reshaper + python-bidi                    |
| Architecture         | MTV + Service Layer                              |
| Locale               | Arabic (`ar`), Timezone: `Africa/Cairo`          |

---

## 3. High-Level Architecture

```mermaid
flowchart TB
    subgraph Client["Client (Browser)"]
        Browser[Web Browser]
    end

    subgraph Django["Django Application"]
        subgraph MiddlewareLayer["Middleware Layer"]
            SM[SecurityMiddleware]
            Session[SessionMiddleware]
            CSRF[CsrfViewMiddleware]
            Auth[AuthenticationMiddleware]
            NM[NotificationMiddleware]
        end

        subgraph URLRouter["URL Routing"]
            RootURLs["ims_project/urls.py"]
            CoreURLs["core/urls.py"]
        end

        subgraph Views["View Layer (core/views/)"]
            DV[dashboard.py]
            FV[factory_views.py]
            CV[customer_views.py]
            IV[inventory_views.py]
            DTV[distributor_views.py]
            WV[wallet_views.py]
            ECV[extra_costs_views.py]
            NV[notification_views.py]
            PV[password_views.py]
            RV[report_views.py]
        end

        subgraph Services["Service Layer (core/services/)"]
            BC[balance_cascade.py]
            WAC[wac_recalculator.py]
            EL[edit_logger.py]
            NS[notification_service.py]
        end

        subgraph Reports["Report Layer (core/reports/)"]
            FR[factory_reports.py]
            CR[customer_reports.py]
            PU[pdf_utils.py]
        end

        subgraph Models["Model Layer (core/models.py)"]
            EM[Entity Models]
            TM[Transaction Models]
            SM2[Supporting Models]
        end

        subgraph Templates["Template Layer (core/templates/)"]
            BT[base.html]
            FT[factory/]
            CT[customer/]
            IT[inventory/]
            OT[Other templates]
        end

        subgraph ContextProcessors["Context Processors"]
            CP[notification_count]
        end
    end

    subgraph Storage["Storage Layer"]
        DB[(SQLite Database)]
        FS[File System<br/>Z_Files/images/]
    end

    Browser -->|HTTP Request| MiddlewareLayer
    MiddlewareLayer --> URLRouter
    URLRouter --> Views
    Views --> Services
    Views --> Reports
    Views --> Templates
    Services --> Models
    Reports --> Models
    Models --> DB
    DTV --> FS
    ContextProcessors --> Models
    Templates -->|HTML Response| Browser
    Reports -->|PDF Response| Browser
```

---

## 4. Directory Structure

```
Inventory Management System V3/
├── manage.py                       # Django management entry point
├── db.sqlite3                      # SQLite database
├── README.md                       # Project overview
│
├── ims_project/                    # Django project configuration
│   ├── settings.py                 # Global settings (DB, middleware, i18n, etc.)
│   ├── urls.py                     # Root URL configuration
│   ├── wsgi.py                     # WSGI entry point
│   └── asgi.py                     # ASGI entry point
│
├── core/                           # Main Django application
│   ├── apps.py                     # App configuration
│   ├── models.py                   # All 19 Django ORM models
│   ├── urls.py                     # App-level URL patterns (50+ routes)
│   ├── middleware.py                # NotificationMiddleware
│   ├── context_processors.py       # Unseen notification count injector
│   │
│   ├── views/                      # Function-based views
│   │   ├── dashboard.py            # Main landing page
│   │   ├── factory_views.py        # Factory CRUD + transactions
│   │   ├── customer_views.py       # Customer CRUD + transactions
│   │   ├── inventory_views.py      # Product stock + analytics dashboard
│   │   ├── distributor_views.py    # Distributor CRUD + API
│   │   ├── wallet_views.py         # Wallet CRUD + API
│   │   ├── extra_costs_views.py    # Cost entries
│   │   ├── notification_views.py   # Notification list + mark-seen
│   │   ├── password_views.py       # Password-gate for protected pages
│   │   └── report_views.py         # PDF report download endpoints
│   │
│   ├── services/                   # Business logic layer
│   │   ├── balance_cascade.py      # Ledger balance replay
│   │   ├── wac_recalculator.py     # Weighted average cost replay
│   │   ├── edit_logger.py          # Audit trail logging
│   │   └── notification_service.py # Auto-generated notifications
│   │
│   ├── reports/                    # PDF generation
│   │   ├── pdf_utils.py            # Shared Arabic text + table helpers
│   │   ├── factory_reports.py      # Factory PDF receipts & statements
│   │   └── customer_reports.py     # Customer PDF receipts & statements
│   │
│   ├── templates/core/             # Django HTML templates
│   │   ├── base.html               # Master layout
│   │   ├── dashboard.html
│   │   ├── password_gate.html
│   │   ├── distributor_list.html
│   │   ├── wallet_list.html
│   │   ├── cost_list.html
│   │   ├── notification_list.html
│   │   ├── factory/                # Factory module templates
│   │   ├── customer/               # Customer module templates
│   │   └── inventory/              # Inventory module templates
│   │
│   ├── tests/                      # Test suite (9 test files)
│   │   ├── test_models.py
│   │   ├── test_balance_cascade.py
│   │   ├── test_wac_recalculator.py
│   │   ├── test_edit_logger.py
│   │   ├── test_factory_views.py
│   │   ├── test_customer_views.py
│   │   ├── test_notifications.py
│   │   ├── test_report_views.py
│   │   └── test_pdf_reports.py
│   │
│   └── migrations/                 # Database migrations
│
├── docs/                           # Documentation
├── Z_Files/images/                 # Uploaded logos and static images
└── Inventory_System_CTk_env/       # Python virtual environment
```

---

## 5. Application Configuration

### 5.1 Settings Highlights (`ims_project/settings.py`)

| Setting             | Value                                     | Purpose                                            |
| ------------------- | ----------------------------------------- | -------------------------------------------------- |
| `LANGUAGE_CODE`     | `"ar"`                                    | Arabic locale for the UI                            |
| `TIME_ZONE`         | `"Africa/Cairo"`                          | Egypt timezone                                      |
| `USE_TZ`            | `False`                                   | Naive datetimes (no timezone conversion)             |
| `IMS_PASSWORD`      | `"2002"`                                  | Password to access protected tabs                    |
| `DEFAULT_AUTO_FIELD`| `BigAutoField`                            | 64-bit auto-increment primary keys                   |

### 5.2 Custom Middleware

**`core.middleware.NotificationMiddleware`** — Debounced notification generation. Runs `generate_all_notifications()` at most once per hour per session by storing a `_notif_last_run` timestamp in the session. This ensures notifications (low stock, stale factories, late payments) stay up-to-date without running on every request.

### 5.3 Context Processors

**`core.context_processors.notification_count`** — Injects `unseen_notification_count` into every template context by querying `Notification.objects.filter(status="unseen").count()`. This powers the notification badge visible across all pages.

---

## 6. Service Layer

The service layer encapsulates complex business logic that is shared across multiple views and must run inside database transactions.

### 6.1 Balance Cascade (`core/services/balance_cascade.py`)

Two functions replay all transactions chronologically to rebuild the `balance_before` / `balance_after` ledger snapshots:

- **`cascade_factory_balances(factory_id)`** — Replays purchases, payments, and returns for a factory. Updates `Factory.current_balance`, `current_quantity`, and `last_purchase_date`.
- **`cascade_customer_balances(customer_id, distributor_id)`** — Replays sales, payments, and returns for a customer-distributor pair. Updates `CustomerDistributorAccount.current_balance`, `current_quantity`, and `last_payment_date`.

Both functions must be called inside `transaction.atomic()`.

### 6.2 WAC Recalculator (`core/services/wac_recalculator.py`)

**`recalculate_product_wac_and_quantity(product_id)`** — Replays all inventory events (factory purchases, factory returns, customer sales, customer returns) in chronological order to recompute `Product.weighted_average_cost` and `Product.available_quantity`. Only purchases affect WAC; other events only change quantity.

### 6.3 Edit Logger (`core/services/edit_logger.py`)

**`log_edits(table_name, record_id, changes)`** — Records field-level changes to the `EditLog` audit table. Accepts a list of `(field_name, old_value, new_value)` tuples and bulk-creates log entries for fields that actually changed.

### 6.4 Notification Service (`core/services/notification_service.py`)

**`generate_all_notifications()`** — Master function that runs three checks:

1. **Stale Factories** — Factories with no purchase in > 7 days
2. **Late Customer Payments** — Customer accounts with balance > 0 and no payment in > 1 week (shows weeks overdue)
3. **Low Stock** — Products where `available_quantity < low_stock_threshold`

Each check is idempotent: it skips creating duplicate unseen notifications.

---

## 7. Password Gate Mechanism

Certain tabs (Factory Accounts, Customer Accounts, Inventory Dashboard) are protected by a simple password gate:

1. When a view detects the user is accessing a protected tab, it checks `request.session` for `ims_unlocked` or a matching `ims_protected_tab` key.
2. If not unlocked, the user is redirected to `/password/` with their intended URL stored in `request.session["ims_next"]`.
3. On correct password entry (`settings.IMS_PASSWORD`), `ims_unlocked = True` is set in the session and the user is redirected back.
4. The view consumes the `ims_unlocked` flag and sets `ims_protected_tab` to the specific tab, so the user stays unlocked for that tab but must re-authenticate for a different protected tab.

---

## 8. PDF Report Generation Pipeline

The PDF subsystem uses **ReportLab** with Arabic text reshaping:

1. **`pdf_utils.py`** — Shared utilities:
   - `reshape(text)` — Applies `arabic_reshaper` + `bidi` for correct RTL rendering
   - Font registration (Windows Arial TTF)
   - Logo builders (company + distributor)
   - Reusable table styles (`styled_table`, `invoice_table`, `payment_table`, `summary_table`)

2. **`factory_reports.py`** — Generates:
   - Purchase receipt PDF (itemized table + balance summary)
   - Payment receipt PDF
   - Return receipt PDF
   - Account statement PDF (full transaction history)

3. **`customer_reports.py`** — Generates:
   - Sales receipt PDF (with discount breakdown)
   - Payment receipt PDF
   - Return receipt PDF
   - Account statement PDF

All reports use the distributor's logo when available, otherwise fall back to the company logo.

---

## 9. Data Integrity Patterns

### 9.1 Atomic Transactions

All write operations that modify multiple tables are wrapped in `@transaction.atomic` decorators. This ensures that either all changes succeed or all are rolled back.

### 9.2 Select for Update

`select_for_update()` is used on `Factory`, `Wallet`, and `CustomerDistributorAccount` models during write operations to prevent concurrent modifications.

### 9.3 Cascade on Edit/Delete

After any transaction edit or delete, the system:
1. Calls `cascade_factory_balances()` or `cascade_customer_balances()` to rewrite all ledger snapshots
2. Calls `recalculate_product_wac_and_quantity()` for all affected products
3. Records field-level changes via `log_edits()` (for edits)

### 9.4 Protect on Delete

All foreign keys use `on_delete=models.PROTECT` (except bill items which use `CASCADE` to their parent bill), preventing accidental deletion of referenced entities.

---

## 10. Data Flow Examples

### 10.1 Purchase from Factory

```mermaid
sequenceDiagram
    participant User as Browser
    participant View as factory_save_purchase
    participant SVC as Services
    participant ORM as Django ORM
    participant DB as SQLite

    User->>View: POST /factory/save-purchase/
    View->>View: Parse & validate JSON items
    View->>ORM: Factory.objects.select_for_update()
    View->>ORM: CREATE FactoryPurchaseBill
    loop Each item
        View->>ORM: Get or CREATE Product
        View->>ORM: Update Product WAC & quantity
        View->>ORM: CREATE FactoryPurchaseBillItem
    end
    View->>ORM: UPDATE Factory balance & quantity
    View-->>User: Redirect with success message
```

### 10.2 Sale to Customer

```mermaid
sequenceDiagram
    participant User as Browser
    participant View as customer_save_sales
    participant SVC as Services
    participant ORM as Django ORM
    participant DB as SQLite

    User->>View: POST /customer/<dist_id>/save-sales/
    View->>View: Parse & validate JSON items
    View->>ORM: CustomerDistributorAccount.select_for_update()
    View->>ORM: Verify stock availability per product
    View->>ORM: CREATE CustomerSalesBill
    loop Each item
        View->>ORM: CREATE CustomerSalesBillItem
        View->>ORM: Decrement Product.available_quantity
    end
    View->>ORM: UPDATE account balance & quantity
    View-->>User: Redirect with success message
```

---

## 11. Migration History from Desktop App

The Django version preserves the same database schema design from the desktop CustomTkinter app:

| Desktop (MVC)          | Django (MTV + Services)            |
| ---------------------- | ---------------------------------- |
| `src/model/`           | `core/models.py`                   |
| `src/controller/`      | `core/views/` + `core/services/`   |
| `src/view/`            | `core/templates/`                  |
| `src/main.py`          | `manage.py` + `ims_project/`       |
| Direct SQLite queries  | Django ORM                          |
| CustomTkinter frames   | HTML templates + Bootstrap          |
| Pillow PDF generation  | ReportLab PDF generation            |
| In-memory state        | Session-based state                  |

---

## 9. Security Considerations

- **Password Protection**: Sensitive areas (accounts, dashboard) require password verification
- **SQL Injection Prevention**: All queries use parameterized statements
- **Transaction Safety**: Database operations wrapped in transactions with rollback on failure
- **Thread Safety**: Separate database connections for background threads

---

## 10. Extensibility Points

| Extension Point       | Description                                                            |
| --------------------- | ---------------------------------------------------------------------- |
| New Distributor       | Add via Distributor module; products auto-categorize                   |
| New Report Type       | Add controller/view in respective module directory                     |
| New Notification Type | Add check method in `MainModel.generate_all_notifications()`           |
| UI Theming            | Modify `ctk.set_appearance_mode()` and `ctk.set_default_color_theme()` |
