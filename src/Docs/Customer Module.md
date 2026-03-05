# Customer Module Documentation

## Overview

The Customer module manages the full lifecycle of customer (مكتب / office) interactions:
- **Sales Bills** — Recording products sold to customers
- **Payments** — Recording money received from customers
- **Returns** — Processing product returns from customers
- **Account Management** — Viewing and managing customer accounts per distributor

**Key distinction:** The Customer module is **distributor-scoped**. When navigating to "المكاتب" from the main sidebar, the user must first select a distributor. All operations within the Customer module are filtered to that distributor's products and customer accounts.

---

## Module Navigation

**Entry Point:** `controller/Customer/customer_controller.py` → `CustomerController`

Before entering, `MainController.choose_customer_distributor()` shows a popup to select a distributor. The selected distributor name is passed to `CustomerController.__init__()`.

The `CustomerView` provides 4 navigation buttons:
| Button | Arabic | Controller Loaded |
|--------|--------|-------------------|
| Sales | فاتورة | `CustomerSalesController` |
| Pay | دفعة | `CustomerPayController` |
| Return | مرتجع | `CustomerReturnController` |
| Accounts | حسابات المكاتب | `CustomerAccountController` (password protected) |

---

## 1. Customer Sales Page

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/Customer/customer_sales_view.py` | `CustomerSalesView` |
| Controller | `controller/Customer/customer_sales_controller.py` | `CustomerSalesController` |
| Model | `model/Customer/customer_sales_model.py` | `CustomerSalesModel` |

### Data Flow
1. User selects customer (filtered by distributor) and fills in product details
2. On product name entry:
   - Validates product exists AND belongs to the selected distributor
   - Returns status: `"OK"`, `"NOT_FOUND"`, or `"WRONG_DISTRIBUTOR"`
   - Auto-fills selling price if available
3. Items added to in-memory list with quantity, price, discount
4. "حفظ الفاتورة" triggers `model.add_sales_transaction()`:
   - Validates stock availability for each product
   - Creates header in `Customer_Sales_Bills`
   - For each item: inserts into `Customer_Sales_Bill_Items`, decrements `Product.available_quantity`
   - If credit (آجل): increases customer account balance
   - If cash (نقدي): no balance change
   - Updates `Customer_Distributor_Accounts` (balance + quantity)
5. Optionally generates PDF receipt

### Key Business Rules
- Only products belonging to the selected distributor can be sold
- Stock must be sufficient (`available_quantity >= sell quantity`)
- If product has never been sold before (`selling_price == 0`), the first sale price becomes the default selling price
- Customer must have an account with this distributor

---

## 2. Customer Payment Page

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/Customer/customer_pay_view.py` | `CustomerPayView` |
| Controller | `controller/Customer/customer_pay_controller.py` | `CustomerPayController` |
| Model | `model/Customer/customer_pay_model.py` | `CustomerPayModel` |

### Data Flow
1. User selects customer (with balance shown), enters amount, selects wallet and date
2. "حفظ الدفعة" triggers `model.add_payment()`:
   - Decreases customer account balance (debt going down)
   - Increases wallet balance (cash coming in)
   - Inserts record into `Customer_Pays` with ledger snapshots
   - Updates `last_payment_date` on the account
3. Optionally generates PDF receipt

### Key Business Rules
- Customer account balance decreases (they're paying off debt)
- Wallet balance increases (receiving money)
- `last_payment_date` is tracked for late-payment notifications

---

## 3. Customer Return Page

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/Customer/customer_return_view.py` | `CustomerReturnView` |
| Controller | `controller/Customer/customer_return_controller.py` | `CustomerReturnController` |
| Model | `model/Customer/customer_return_model.py` | `CustomerReturnModel` |

### UI Layout
Uses **pack layout** — single column with all sections stacked vertically:
- Title showing distributor name
- Header section: customer combobox, date, reason (packed side="right")
- Add item section: product entry, quantity, price, add button
- Treeview table with columns: index, product, quantity, price, total
- Bottom: delete button + total label
- Action: save + cancel

### Data Flow
1. User selects customer, types product name:
   - Validates product exists AND belongs to this distributor
   - Validates customer has previously purchased this product
   - Auto-fills last purchase price from the customer's history
2. Items added to list
3. "حفظ المرتجع" triggers `model.add_return_transaction()`:
   - Creates header in `Customer_Returns`
   - For each item: inserts into `Customer_Return_Items`, increments `Product.available_quantity` (stock returns)
   - Decreases customer account balance (they owe less now)
   - Decreases customer account quantity
4. Optionally generates PDF receipt

### Key Business Rules
- Only products the customer has previously bought (from this distributor) can be returned
- Unlike factory returns, customer returns **increase** product stock
- Customer account balance decreases (returning means less debt)
- Each product can only appear once per return

---

## 4. Customer Accounts Page

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/Customer/customer_account_view.py` | `CustomerAccountView` |
| Controller | `controller/Customer/customer_account_controller.py` | `CustomerAccountController` |
| Model | `model/Customer/customer_account_model.py` | `CustomerAccountModel` |

### UI Features
- **Treeview** listing all customers for the selected distributor: name, balance, quantity
- **Search** by customer name
- **Add customer** form: name, initial balance, initial quantity
  - If customer exists as an entity but has no account with this distributor → creates the junction record
  - If customer doesn't exist at all → creates both `Customer` and `Customer_Distributor_Accounts` records
- **Double-click** → opens Account Details page

### Password Protection
Same as factory accounts — requires app password to access.

---

## 5. Customer Account Details Page

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/Customer/customer_account_details_view.py` | `CustomerAccountDetailsView` |
| Controller | `controller/Customer/customer_account_details_controller.py` | `CustomerAccountDetailsController` |
| Model | `model/Customer/customer_account_details_model.py` | `CustomerAccountDetailsModel` |

### UI Features
- Customer name + balance + quantity displayed at top
- **Edit customer name** button
- **Transaction history**: all sales, payments, returns sorted by date
- **Double-click** a transaction → details popup (with edit capability)
- **Print account statement** button → PDF via `AccountReportController`

### Transaction Editing
- Sales: `edit_sales_controller.py` via `EditBillPopupView` (shared view)
- Payments: `edit_payment_controller.py` via `EditPaymentPopupView`
- Returns: `edit_return_controller.py` via `EditBillPopupView`
- After edits: `balance_cascade.cascade_customer_balances()` recalculates all snapshots
- All edits are logged to `Edit_Log` via `edit_logger.log_edits()`

---

## Report Generation

| Report | Controller | Output |
|--------|-----------|--------|
| Sales receipt | `sales_report_controller.py` | PDF |
| Payment receipt | `customer_pay_report_controller.py` | PDF |
| Return receipt | `customer_return_report_controller.py` | PDF |
| Account statement | `account_report_controller.py` | PDF |

---

## Factory vs Customer: Key Differences

| Aspect | Factory | Customer |
|--------|---------|----------|
| Scope | Global (no distributor filter) | Per-distributor |
| Purchase/Sale direction | Buy FROM factory | Sell TO customer |
| Return direction | Return TO factory (stock decreases) | Return FROM customer (stock increases) |
| Payment direction | Pay factory (wallet ↓, factory balance ↓) | Receive from customer (wallet ↑, customer balance ↓) |
| Product validation | Must have been purchased from this factory | Must belong to distributor AND been sold to this customer |
| Account entity | `Factories` table directly | `Customer_Distributor_Accounts` junction table |
