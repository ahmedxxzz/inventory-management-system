# Supporting Modules Documentation

## Overview

These standalone modules handle secondary functions of the system:
1. **Wallets** — Cash box management
2. **Distributors** — Distributor/brand management
3. **Extra Costs** — Miscellaneous expense tracking
4. **Notifications** — System-generated alerts

---

## 1. Wallets Module

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/wallet_view.py` | `WalletView` |
| Controller | `controller/wallet_controller.py` | `WalletController` |
| Model | `model/wallet_model.py` | `WalletModel` |

### Purpose
Manages cash boxes (خزنات). Wallets are used as source/destination for payments.

### UI Features
- **Add wallet** form: name + initial balance (with numeric validation via `validate_Entry`)
- **Treeview** listing all wallets: name, current balance
- **Edit/Delete** on selection
- Input validation: balance field only accepts float values (`validate='key'`, `validatecommand`)

### Model Methods
| Method | Description |
|--------|-------------|
| `get_wallets()` | Returns `(name, current_balance)` for all wallets |
| `add_wallet(name, balance)` | Creates new wallet |
| `update_wallet(id, name, balance)` | Updates wallet name and balance |
| `delete_wallet(id)` | Deletes a wallet |
| `wallet_exists(name)` | Checks for name uniqueness |
| `new_wallet_name_exist(id, name)` | Checks if new name conflicts with another wallet |

### Balance Updates (External)
Wallet balances are modified by:
- **Factory payments** → wallet balance decreases
- **Customer payments** → wallet balance increases
- **Extra costs** → wallet balance decreases

---

## 2. Distributors Module

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/distributor_view.py` | `DistributorView` |
| Controller | `controller/distributor_controller.py` | `DistributorController` |
| Model | `model/distributor_model.py` | `DistributorModel` |

### Purpose
Manages product distributors/brands. Distributors are linked to products and customer accounts.

### UI Features
- **Add distributor** form: name + optional logo image
- **List** of distributors with logo preview
- **Edit/Delete** on selection

### Model Methods
| Method | Description |
|--------|-------------|
| `get_distributors()` | Returns `(name, logo_path)` for all distributors |
| `add_distributor(name, logo_path)` | Creates new distributor with optional logo |
| `update_distributor(id, name, logo_path)` | Updates distributor details |
| `delete_distributor(id)` | Deletes distributor (blocked if products or accounts exist) |
| `distributor_exists(name)` | Checks for name uniqueness |

### Deletion Protection
Distributors cannot be deleted if they have:
- Products referencing them (`Product.distributor_id`)
- Customer accounts referencing them (`Customer_Distributor_Accounts.distributor_id`)

An appropriate Arabic error message is shown in each case.

### Logo Management
- Logo images are stored as file paths in `logo_path` column
- When a distributor is deleted, the associated image file is also removed from disk

---

## 3. Extra Costs Module

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/extra_costs_view.py` | `ExtraCostView` |
| Controller | `controller/extra_costs_controller.py` | `ExtraCostController` |
| Model | `model/extra_costs_model.py` | `ExtraCostModel` |

### Purpose
Tracks miscellaneous expenses (rent, utilities, etc.) that are deducted from a wallet.

### UI Features
- **Add cost** form: description, amount (with numeric validation), wallet selection
- **Treeview** showing all expenses: description, date, amount, wallet name
- Date is automatically set to current datetime on save

### Model Methods
| Method | Description |
|--------|-------------|
| `get_ExtraCosts()` | Returns all costs with wallet name (JOIN) |
| `get_wallets()` | Returns wallet names for dropdown |
| `save_adds(description, price, wallet)` | Creates expense, deducts from wallet balance |

### Key Business Rules
- Wallet balance must be sufficient to cover the expense
- Date is auto-generated as `YYYY-MM-DD HH:MM:SS`
- Extra costs appear in the Dashboard profit calculation

---

## 4. Notifications Module

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/notification_view.py` | `NotificationView` |
| Controller | `controller/notification_controller.py` | `NotificationController` |
| Model | `model/notification_model.py` | `NotificationModel` |

### Purpose
Displays system-generated alerts. Notifications are created automatically by the `MainModel` background thread.

### Notification Types

| Type | Arabic | Trigger | Reference |
|------|--------|---------|-----------|
| `stale_factory` | مصنع راكد | Factory has no purchases in > 7 days | `factory_id` |
| `late_payment` | تأخر سداد | Customer account has `current_balance > 0` and `last_payment_date` is > 1 week ago | `account_id` |
| `low_stock` | نقص مخزون | Product `available_quantity < low_stock_threshold` | `product_id` |

### Generation Logic (in `MainModel`)
- Runs in a **background thread** on app startup
- Uses its own `sqlite3.Connection` for thread safety
- Re-checks every **1 hour** (3,600,000ms) via `root.after()`
- Deduplication: only creates a new notification if no matching `unseen` notification exists
- Late payment notifications are **updated** (message text changed) rather than duplicated

### UI Features
- **Treeview** showing: date/time, message, status (unseen/seen)
- **Filter by distributor** dropdown (links notifications back via JOINs)
- **Mark all as seen** button
- Notification count badge on main sidebar button (red background when count > 0)

### Model Methods
| Method | Description |
|--------|-------------|
| `get_notifications_by_distributor(name)` | Fetches notifications, optionally filtered by distributor via complex JOINs |
| `mark_all_as_seen()` | Updates all `unseen` notifications to `seen` |
