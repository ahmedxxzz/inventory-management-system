# System Architecture — Inventory Management System V3

## Overview

**Elbahgy Inventory Management System** is a desktop application for managing factory purchases, customer sales, inventory tracking, payments, returns, and financial reporting. The application is built in Python using **CustomTkinter** for the UI and **SQLite** for data persistence.

---

## Technology Stack

| Layer          | Technology                                      |
|----------------|------------------------------------------------|
| Language       | Python 3.x                                      |
| UI Framework   | CustomTkinter (CTk) + tkinter (Treeview, messagebox) |
| Database       | SQLite 3 (single file: `IMS.db`)               |
| PDF Reports    | ReportLab + arabic_reshaper + python-bidi       |
| Logging        | Python `logging` module (session-based log files) |
| Configuration  | JSON file (`Z_Files/app_config.json`)           |

---

## Architecture Pattern: MVC (Model–View–Controller)

The system follows a strict **MVC** separation:

```
┌──────────────┐     ┌──────────────────┐     ┌──────────────┐
│     View     │◄───►│    Controller    │◄───►│    Model     │
│  (UI/Layout) │     │ (Business Logic) │     │  (Database)  │
└──────────────┘     └──────────────────┘     └──────────────┘
```

- **View** (`view/`): Builds the UI using CustomTkinter widgets. Contains no business logic. Exposes widget references and dialog methods (`show_error`, `show_info`, `ask_yes_no`).
- **Controller** (`controller/`): Wires view events to model operations. Handles validation, data transformation, and navigation flow.
- **Model** (`model/`): Executes SQL queries against the SQLite database. Handles transactions with explicit `BEGIN TRANSACTION` / `COMMIT` / `ROLLBACK`.

**Rules enforced:**
- Views never import models
- Models never import views
- Controllers import both and mediate between them
- Dialog boxes (messagebox) are called from the View layer

---

## Application Startup Flow

```
main.py
  └─► ctk.CTk() root window created (dark mode, blue theme, maximized)
  └─► MainController(root)
        ├─► MainModel() — opens/creates IMS.db, runs migrations
        ├─► MainView(root) — creates sidebar with 8 navigation buttons
        ├─► Starts background thread for notification checks (hourly)
        └─► Binds sidebar buttons to _menu_buttons_switching()
```

---

## Navigation Architecture

The app uses a **two-level navigation** system:

### Level 1: Main Sidebar (MainView)
A fixed sidebar on the left with 8 buttons (Arabic labels):

| Button      | Arabic Label | Opens Module       |
|-------------|-------------|-------------------|
| Factories   | المصانع      | FactoryController  |
| Customers   | المكاتب      | CustomerController (requires distributor selection) |
| Inventory   | المخزن       | InventoryController |
| Distributors| الموزعين     | DistributorController |
| Wallet      | الخزنة       | WalletController   |
| Extra Costs | المصاريف     | ExtraCostController |
| Notifications| الاشعارات   | NotificationController |
| Exit        | الخروج       | root.destroy()     |

### Level 2: Module Sub-navigation (e.g., FactoryView, CustomerView)
Each module has its own horizontal button bar for sub-pages:

**Factory Module:** فاتورة (Buy) | دفعة (Pay) | مرتجع (Return) | حسابات المصانع (Accounts)

**Customer Module:** فاتورة (Sales) | دفعة (Pay) | مرتجع (Return) | حسابات المكاتب (Accounts)

**Inventory Module:** كل الموزعين (All Distributors) | [Distributor tabs...] | الرئيسية (Dashboard)

### Frame Management
When switching between pages:
1. All current child frames are destroyed (`frame.destroy()`)
2. The `Frames` list is cleared
3. The new controller is instantiated (lazy import)
4. The new view is appended to `Frames`

This ensures only one sub-page is visible at a time and prevents memory leaks.

---

## Password Protection

The **Accounts** pages for both Factory and Customer modules require a password. The password is stored in `Z_Files/app_config.json` (default: `"2002"`). A popup dialog prompts the user before navigating to these pages.

---

## Project File Structure

```
src/
├── main.py                     # Entry point
├── config.py                   # Loads app_config.json
├── logger.py                   # Session-based logging setup
├── IMS.db                      # SQLite database (auto-created)
│
├── controller/                 # Controllers (business logic)
│   ├── main_controller.py      # Root navigation controller
│   ├── distributor_controller.py
│   ├── extra_costs_controller.py
│   ├── wallet_controller.py
│   ├── notification_controller.py
│   ├── Factory/                # Factory sub-controllers
│   │   ├── factory_controller.py           # Factory navigation
│   │   ├── factory_buy_controller.py       # Purchase bill creation
│   │   ├── factory_pay_controller.py       # Payment recording
│   │   ├── factory_return_controller.py    # Return processing
│   │   ├── factory_account_controller.py   # Account listing
│   │   ├── factory_account_details_controller.py  # Single factory details
│   │   ├── factory_buy_report_controller.py       # Purchase PDF
│   │   ├── factory_pay_report_controller.py       # Payment PDF
│   │   ├── factory_return_report_controller.py    # Return PDF
│   │   ├── account_report_controller.py           # Account statement PDF
│   │   ├── edit_purchase_controller.py    # Edit existing purchase
│   │   ├── edit_payment_controller.py     # Edit existing payment
│   │   ├── edit_return_controller.py      # Edit existing return
│   │   └── show_details_popup_controller.py  # Transaction details popup
│   ├── Customer/               # Customer sub-controllers (mirror structure)
│   │   ├── customer_controller.py
│   │   ├── customer_sales_controller.py
│   │   ├── customer_pay_controller.py
│   │   ├── customer_return_controller.py
│   │   ├── customer_account_controller.py
│   │   ├── customer_account_details_controller.py
│   │   ├── sales_report_controller.py
│   │   ├── customer_pay_report_controller.py
│   │   ├── customer_return_report_controller.py
│   │   ├── account_report_controller.py
│   │   ├── edit_sales_controller.py
│   │   ├── edit_payment_controller.py
│   │   ├── edit_return_controller.py
│   │   └── show_details_popup_controller.py
│   └── Inventory/
│       ├── inventory_controller.py
│       ├── inventory_dashboard_controller.py
│       └── inventory_details_controller.py
│
├── model/                      # Models (database access)
│   ├── main_model.py           # DB setup, tables, notifications
│   ├── distributor_model.py
│   ├── extra_costs_model.py
│   ├── wallet_model.py
│   ├── notification_model.py
│   ├── Factory/
│   │   ├── factory_buy_model.py
│   │   ├── factory_pay_model.py
│   │   ├── factory_return_model.py
│   │   ├── factory_account_model.py
│   │   ├── factory_account_details_model.py
│   │   ├── account_report_model.py
│   │   └── show_details_popup_model.py
│   ├── Customer/
│   │   ├── customer_sales_model.py
│   │   ├── customer_pay_model.py
│   │   ├── customer_return_model.py
│   │   ├── customer_account_model.py
│   │   ├── customer_account_details_model.py
│   │   ├── account_report_model.py
│   │   └── show_details_popup_model.py
│   ├── Inventory/
│   │   ├── inventory_model.py
│   │   ├── inventory_dashboard_model.py
│   │   └── inventory_details_model.py
│   └── utils/
│       ├── balance_cascade.py     # Ledger recalculation
│       ├── wac_recalculator.py    # Weighted Average Cost replay
│       └── edit_logger.py         # Audit trail logging
│
├── view/                       # Views (UI layout)
│   ├── main_view.py            # Sidebar + distributor popup
│   ├── distributor_view.py
│   ├── extra_costs_view.py
│   ├── wallet_view.py
│   ├── notification_view.py
│   ├── edit_payment_popup.py   # Shared payment edit popup
│   ├── Factory/
│   │   ├── factory_view.py                 # Factory sub-nav bar
│   │   ├── factory_buy_view.py             # Purchase bill form
│   │   ├── factory_pay_view.py             # Payment form
│   │   ├── factory_return_view.py          # Return form
│   │   ├── factory_account_view.py         # Account list + add
│   │   ├── factory_account_details_view.py # Single factory details
│   │   └── show_details_popup_view.py      # Transaction details popup
│   ├── Customer/                           # Mirror structure
│   │   ├── customer_view.py
│   │   ├── customer_sales_view.py
│   │   ├── customer_pay_view.py
│   │   ├── customer_return_view.py
│   │   ├── customer_account_view.py
│   │   ├── customer_account_details_view.py
│   │   └── show_details_popup_view.py
│   ├── Inventory/
│   │   ├── inventory_view.py
│   │   ├── inventory_dashboard_view.py
│   │   └── inventory_details_view.py
│   └── shared/
│       ├── edit_bill_popup_view.py         # Generic bill edit popup
│       └── edit_payment_popup_view.py
│
├── tests/                      # Test suite
├── logs/                       # Session log files
├── Z_Files/                    # Resources
│   ├── app_config.json         # App settings
│   ├── images/                 # Logo, icons
│   ├── reports/                # Generated PDF reports
│   └── required files/         # Fonts, templates
└── Docs/                       # This documentation
```

---

## Data Flow Example: Factory Purchase

```
User fills form in FactoryBuyView
        │
        ▼
FactoryBuyController._add_item_to_list()
  ├─► Validates product name via model.get_product_details_for_purchase()
  ├─► Adds item to in-memory list
  └─► Updates treeview in view
        │
User clicks "حفظ الفاتورة"
        │
        ▼
FactoryBuyController._save_bill()
  ├─► Collects header data from view
  ├─► Calls model.save_purchase_bill(bill_data)
  │     ├─► BEGIN TRANSACTION
  │     ├─► Gets factory balance_before
  │     ├─► Calculates balance_after (if credit)
  │     ├─► INSERT INTO Factory_Purchases_Bills
  │     ├─► For each item:
  │     │     ├─► Find or CREATE Product
  │     │     ├─► INSERT INTO Factory_Purchases_Bill_Items
  │     │     ├─► UPDATE Product (quantity + WAC)
  │     │     └─► UPDATE Factories (balance, quantity, last_purchase_date)
  │     └─► COMMIT
  ├─► Shows success message via view.show_info()
  ├─► Optionally generates PDF report
  └─► Clears form
```

---

## Shared Database Connection

A single `sqlite3.Connection` is created in `MainModel.__init__()` and passed down to every sub-controller/model via constructor injection. The connection has `PRAGMA foreign_keys = ON` enabled.

**Exception:** Notification generation runs in a background thread with its own separate connection to avoid thread-safety issues.

---

## Logging

The `logger.py` module creates:
- One log file per session: `logs/session_YYYY-MM-DD_HH-MM-SS.log`
- File handler: DEBUG level (all messages)
- Console handler: WARNING level and above
- Format: `timestamp | LEVEL | module_name | message`

All modules use `from logger import get_logger; logger = get_logger(__name__)`.

---

## Arabic / RTL Support

The UI is designed for Arabic (RTL) users:
- Entry fields use `justify='right'` for right-aligned text input
- Labels use Arabic text directly (no reshaping needed in most views)
- `factory_buy_view.py` uses `arabic_reshaper` + `python-bidi` for treeview labels via `_rtl_text()` helper
- Report generation (PDF) uses `arabic_reshaper` + `python-bidi` for proper glyph rendering
- `\u202B` RTL embedding character used in edit popups for proper cursor behavior
