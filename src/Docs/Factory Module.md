# Factory Module Documentation

## Overview

The Factory module manages the full lifecycle of factory (supplier) interactions:
- **Purchase Bills** — Recording what was bought from factories
- **Payments** — Recording money paid to factories
- **Returns** — Returning products back to factories
- **Account Management** — Viewing and managing factory accounts and transaction history

---

## Module Navigation

**Entry Point:** `controller/Factory/factory_controller.py` → `FactoryController`

The `FactoryView` provides 4 navigation buttons:
| Button | Arabic | Controller Loaded |
|--------|--------|-------------------|
| Buy | فاتورة | `FactoryBuyController` |
| Pay | دفعة | `FactoryPayController` |
| Return | مرتجع | `FactoryReturnController` |
| Accounts | حسابات المصانع | `FactoryAccountController` (password protected) |

---

## 1. Factory Purchase (Buy) Page

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/Factory/factory_buy_view.py` | `FactoryBuyView` |
| Controller | `controller/Factory/factory_buy_controller.py` | `FactoryBuyController` |
| Model | `model/Factory/factory_buy_model.py` | `FactoryBuyModel` |

### UI Layout
Uses a **two-column grid** layout:
- **Left Frame** (input form): Factory selection, date, product name, quantity, price, discount, distributor, payment status (cash/credit), action buttons
- **Right Frame** (bill preview): Treeview table of added items, total amount, save/cancel buttons

**RTL Support:** Uses `arabic_reshaper` + `python-bidi` via `_rtl_text()` helper method for all labels and treeview data.

### Data Flow
1. User selects factory and fills in product details
2. On product name entry + Enter/Tab:
   - Controller queries model for product details (distributor, last price)
   - If product exists: auto-fills price and distributor
   - If product is new: enables distributor combobox for selection
3. "إضافة الصنف" adds item to in-memory list and treeview
4. Supports **add/edit/delete** modes for items before saving
5. "حفظ الفاتورة" triggers `model.save_purchase_bill()`:
   - Creates bill header in `Factory_Purchases_Bills`
   - For each item: creates/updates `Product`, inserts into `Factory_Purchases_Bill_Items`
   - Recalculates product WAC (Weighted Average Cost)
   - Updates `Factories` balance and quantity
   - If credit: increases factory balance; if cash: no balance change
6. Optionally generates PDF receipt via `FactoryBuyReportController`

### Key Business Rules
- Product WAC is recalculated on every purchase: `new_WAC = (old_qty × old_WAC + new_qty × net_price) / total_qty`
- New products can be created inline — user just types a name that doesn't exist
- Factory/date header fields are locked after the first item is added

---

## 2. Factory Payment Page

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/Factory/factory_pay_view.py` | `FactoryPayView` |
| Controller | `controller/Factory/factory_pay_controller.py` | `FactoryPayController` |
| Model | `model/Factory/factory_pay_model.py` | `FactoryPayModel` |

### UI Layout
Uses a **grid layout** — simple form with one field per row:
- Row 0: Factory selection (combobox)
- Row 1: Amount to pay (text entry)
- Row 2: Wallet selection (combobox)
- Row 3: Wallet balance display
- Row 4: Payment date (day/month/year option menus)
- Buttons: Save + Clear

Labels are in column 1 (sticky "e" / right-aligned), inputs in column 0 (sticky "ew" / expanding).

### Data Flow
1. User selects factory, enters amount, selects wallet and date
2. "حفظ الدفعة" triggers `model.add_payment()`:
   - Checks wallet has sufficient balance
   - Decreases factory balance
   - Decreases wallet balance
   - Inserts record into `Factory_Pays` with balance snapshots
3. Optionally generates PDF receipt

### Key Business Rules
- Wallet balance must be >= payment amount (enforced in model)
- Factory balance decreases (debt is being paid off)
- Wallet balance decreases (cash leaving the wallet)

---

## 3. Factory Return Page

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/Factory/factory_return_view.py` | `FactoryReturnView` |
| Controller | `controller/Factory/factory_return_controller.py` | `FactoryReturnController` |
| Model | `model/Factory/factory_return_model.py` | `FactoryReturnModel` |

### UI Layout
Uses a **grid layout** with fields on separate rows:

**Header Section** (top_frame, grid):
| Row | Label | Widget |
|-----|-------|--------|
| 0 | :المصنع | Factory combobox (readonly) |
| 1 | :التاريخ | Day/Month/Year option menus |
| 2 | :سبب الاسترجاع | Reason entry (optional) |

**Add Item Section** (add_item_frame, grid):
| Row | Label | Widget |
|-----|-------|--------|
| 0 | Section title | "إضافة صنف للمرتجع" |
| 1 | :الصنف | Product name entry |
| 2 | :الكمية | Quantity entry |
| 3 | :السعر | Price entry |
| 4 | — | Add button (centered) |

**Below:** Treeview table, delete button + total label, save/cancel buttons.

### Data Flow
1. User selects factory and date
2. Types product name and presses Enter:
   - Controller validates product exists AND was previously purchased from this factory
   - Auto-fills last purchase price
   - Focus moves to quantity field
3. Quantity Enter → focus moves to price
4. Price Enter → item added to list
5. "حفظ المرتجع" triggers `model.add_return_transaction()`:
   - Validates each product has sufficient stock (`available_quantity >= return quantity`)
   - Creates header in `Factory_Returns`
   - For each item: inserts into `Factory_Return_Items`, decrements `Product.available_quantity`
   - Decreases factory balance (less owed to them)
   - Decreases factory quantity
6. Optionally generates PDF receipt

### Key Business Rules
- Only products previously purchased from the selected factory can be returned
- Stock must be sufficient for the return quantity
- Each product can only appear once per return bill
- Header fields (factory/date) lock after first item is added
- Factory balance decreases (returning goods means less debt)

---

## 4. Factory Accounts Page

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/Factory/factory_account_view.py` | `FactoryAccountView` |
| Controller | `controller/Factory/factory_account_controller.py` | `FactoryAccountController` |
| Model | `model/Factory/factory_account_model.py` | `FactoryAccountModel` |

### UI Features
- **Treeview** listing all factories with: name, balance, quantity
- **Search** by factory name (LIKE query)
- **Add factory** form: name, initial balance, initial quantity
- **Double-click** a factory row → opens Account Details page

### Password Protection
Navigating to this page requires entering the app password (from `config.py`).

---

## 5. Factory Account Details Page

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/Factory/factory_account_details_view.py` | `FactoryAccountDetailsView` |
| Controller | `controller/Factory/factory_account_details_controller.py` | `FactoryAccountDetailsController` |
| Model | `model/Factory/factory_account_details_model.py` | `FactoryAccountDetailsModel` |

### UI Features
- Factory name + balance + quantity displayed at top
- **Edit factory name** button (popup with RTL support using `\u202B`)
- **Transaction history** treeview: all purchases, payments, returns sorted by date (newest first)
- **Double-click** a transaction → opens details popup (`ShowDetailsPopupController`)
- **Print account statement** button → generates PDF via `AccountReportController`

### Transaction Details Popup
- Loaded by `show_details_popup_controller.py` + `show_details_popup_view.py` + `show_details_popup_model.py`
- Shows full line items for purchases, returns, or payment details
- Supports **editing** transactions via `edit_purchase_controller.py`, `edit_payment_controller.py`, `edit_return_controller.py`
- After edits: `balance_cascade.cascade_factory_balances()` recalculates all ledger snapshots

---

## Report Generation

| Report | Controller | Output |
|--------|-----------|--------|
| Purchase receipt | `factory_buy_report_controller.py` | PDF in `Z_Files/reports/` |
| Payment receipt | `factory_pay_report_controller.py` | PDF |
| Return receipt | `factory_return_report_controller.py` | PDF |
| Account statement | `account_report_controller.py` | PDF |

All report controllers use `arabic_reshaper` + `python-bidi` for proper Arabic text rendering in PDFs.
