# Templates & Frontend Documentation

## 1. Template Hierarchy

All templates reside in `core/templates/core/` and use Django's template inheritance.

### Base Template

**`base.html`** — Master layout providing:
- HTML boilerplate with RTL direction (`dir="rtl"`, `lang="ar"`)
- Sidebar navigation with links to all modules
- Notification badge (via `{{ unseen_notification_count }}` context processor)
- Message display area (Django messages framework → Bootstrap alerts)
- Block tags for child templates: `{% block content %}`, etc.

### Template Tree

```
core/templates/core/
│
├── base.html                          ← Master layout
│
├── dashboard.html                     ← Landing page (extends base.html)
├── password_gate.html                 ← Password entry form
├── distributor_list.html              ← Distributor CRUD page
├── wallet_list.html                   ← Wallet CRUD page
├── cost_list.html                     ← Extra costs list + add form
├── notification_list.html             ← Notification list with filters
│
├── factory/                           ← Factory module templates
│   ├── module.html                    ← Tab container (extends base.html)
│   ├── _tab_purchase.html             ← Purchase tab content (included)
│   ├── _tab_payment.html              ← Payment tab content (included)
│   ├── _tab_return.html               ← Return tab content (included)
│   ├── _tab_accounts.html             ← Accounts tab content (included)
│   ├── account_detail.html            ← Single factory transaction history
│   └── transaction_detail.html        ← Single transaction view + edit form
│
├── customer/                          ← Customer module templates
│   ├── select_distributor.html        ← Distributor card selection
│   ├── module.html                    ← Tab container (extends base.html)
│   ├── _tab_sales.html                ← Sales tab content (included)
│   ├── _tab_payment.html              ← Payment tab content (included)
│   ├── _tab_return.html               ← Return tab content (included)
│   ├── _tab_accounts.html             ← Accounts tab content (included)
│   ├── account_detail.html            ← Single customer transaction history
│   └── transaction_detail.html        ← Single transaction view + edit form
│
└── inventory/                         ← Inventory module templates
    ├── module.html                    ← Tab container (extends base.html)
    ├── _tab_details.html              ← Product stock list (included)
    └── _tab_dashboard.html            ← Analytics dashboard (included)
```

### Naming Convention

- **`module.html`** — The main entry-point template for each module
- **`_tab_*.html`** — Partial templates prefixed with `_` that are `{% include %}`-ed by the module template based on the active tab
- **`*_detail.html`** — Detail/drill-down pages for accounts or transactions
- **`*_list.html`** — List pages for standalone CRUD entities

---

## 2. Tab-Based Navigation Pattern

The Factory, Customer, and Inventory modules use a **single-page tab pattern**:

### How It Works

1. **URL parameter** `?tab=<name>` determines the active tab
2. **View function** provides the appropriate context based on the tab value
3. **Module template** renders tab navigation buttons and `{% include %}`-s the matching `_tab_*.html` partial

### Factory Tabs

| Tab Value   | Partial Template       | Context Provided                        |
| ----------- | ---------------------- | --------------------------------------- |
| `purchase`  | `_tab_purchase.html`   | `factories`, `distributors`             |
| `payment`   | `_tab_payment.html`    | `factories`, `wallets`                  |
| `return`    | `_tab_return.html`     | `factories`                             |
| `accounts`  | `_tab_accounts.html`   | `factories` (filtered by search `q`)    |

**Note:** The `accounts` tab is password-protected.

### Customer Tabs

| Tab Value   | Partial Template       | Context Provided                        |
| ----------- | ---------------------- | --------------------------------------- |
| `sales`     | `_tab_sales.html`      | `customers`, `distributor`              |
| `payment`   | `_tab_payment.html`    | `customers`, `wallets`, `distributor`   |
| `return`    | `_tab_return.html`     | `customers`, `distributor`              |
| `accounts`  | `_tab_accounts.html`   | `accounts` (filtered by search `q`)     |

**Note:** The `accounts` tab is password-protected. Customer data is scoped to the selected distributor.

### Inventory Tabs

| Tab Value        | Partial Template       | Context Provided                              |
| ---------------- | ---------------------- | --------------------------------------------- |
| `all`            | `_tab_details.html`    | `products` (all), `distributors`              |
| `<dist_id>`      | `_tab_details.html`    | `products` (filtered), `current_distributor_obj` |
| `dashboard`      | `_tab_dashboard.html`  | `top_products`, `profit_summary`, filter params |

**Note:** The `dashboard` tab is password-protected.

---

## 3. AJAX Endpoints

Several endpoints return JSON data for dynamic UI features:

### Distributor Dropdown

**`GET /api/distributors/`** → `[{"id": 1, "name": "..."}, ...]`

Used when dynamically populating distributor dropdowns in forms.

### Wallet Dropdown

**`GET /api/wallets/`** → `[{"id": 1, "name": "...", "current_balance": 1500.00}, ...]`

Used to show available wallets with their current balance.

### Factory Balance

**`GET /api/factory/<pk>/balance/`** → `{"id": 1, "name": "...", "current_balance": 5000.00, "current_quantity": 120}`

Used to display real-time factory balance when a factory is selected.

### Customer Balance

**`GET /api/customer/<cust_id>/distributor/<dist_id>/balance/`** → `{"customer_id": 1, "distributor_id": 2, "current_balance": 3000.00, "current_quantity": 45}`

Used to display real-time customer account balance when a customer is selected.

### Product Search

**`GET /api/products/search/?q=<term>&distributor_id=<id>&factory_name=<name>`** → `[{"id": 1, "name": "...", "distributor_name": "...", "selling_price": 50.00, "available_quantity": 100, "last_price": 40.00}, ...]`

Used for:
- Auto-complete product search in purchase/sales/return forms
- Filtering by distributor
- Fetching last purchase price from a specific factory

---

## 4. Form Submission Pattern

### Simple Forms (Distributors, Wallets, Costs)

Standard HTML form → POST → Server-side validation → Redirect with Django messages.

### Transaction Forms (Purchases, Sales, Returns)

These use a **JSON items pattern**:

1. User adds line items dynamically via JavaScript
2. Items are stored in a JavaScript array on the client
3. On submit, items are serialized to JSON and placed in a hidden `<input name="items">` field
4. The view parses the JSON: `json.loads(request.POST.get("items", "[]"))`
5. Each item typically contains: `product_name`, `quantity`, `price`, `discount` (optional), `distributor_name` (for new products)

### Example JSON Items Payload

```json
[
  {
    "product_name": "صنف أ",
    "quantity": 10,
    "price": "50.00",
    "discount": "5.00",
    "distributor_name": "موزع 1"
  },
  {
    "product_name": "صنف ب",
    "quantity": 5,
    "price": "100.00",
    "discount": "0",
    "distributor_name": ""
  }
]
```

---

## 5. PDF Report Download Flow

```mermaid
sequenceDiagram
    participant Browser
    participant ReportView as report_views.py
    participant Generator as factory_reports.py / customer_reports.py
    participant PDFUtils as pdf_utils.py
    participant ReportLab

    Browser->>ReportView: GET /factory/transaction/purchase/5/pdf/
    ReportView->>ReportView: Fetch bill + items from DB
    ReportView->>Generator: generate_purchase_pdf(bill, items)
    Generator->>PDFUtils: reshape(arabic_text)
    Generator->>PDFUtils: build_logo()
    Generator->>PDFUtils: build_header_row(...)
    Generator->>PDFUtils: invoice_table(data, ...)
    Generator->>ReportLab: SimpleDocTemplate.build(elements)
    ReportLab-->>Generator: PDF bytes (BytesIO)
    Generator-->>ReportView: PDF bytes
    ReportView-->>Browser: HttpResponse(pdf_bytes, content_type="application/pdf")
```

### Arabic Text Rendering

All text displayed in PDFs goes through:
1. **`arabic_reshaper.reshape(text)`** — Connects Arabic letter forms
2. **`bidi.algorithm.get_display(reshaped)`** — Applies Unicode BiDi algorithm for correct RTL ordering

### Logo Logic

- **Factory reports:** Use company logo (`Z_Files/images/Golden_Rose.png`)
- **Customer reports:** Use distributor logo if available (`distributor.logo_path`), fall back to company logo

---

## 6. Message Framework Integration

Django's messages framework is used for user feedback. In `settings.py`:

```python
MESSAGE_TAGS = {
    message_constants.ERROR: "danger",  # Maps to Bootstrap's .alert-danger
}
```

Messages are rendered in `base.html` and automatically displayed after redirects:
- **Success:** Green alert (e.g., "تم حفظ فاتورة الشراء رقم #5 بنجاح.")
- **Error:** Red alert (e.g., "رصيد الخزنة غير كافٍ لإتمام العملية.")

---

## 7. Password-Protected Tabs

Three tabs require password authentication:

| Module    | Tab          | Session Key                      |
| --------- | ------------ | -------------------------------- |
| Factory   | `accounts`   | `ims_protected_tab = "factory_accounts"` |
| Customer  | `accounts`   | `ims_protected_tab = "customer_accounts_<dist_id>"` |
| Inventory | `dashboard`  | `ims_protected_tab = "inventory_dashboard"` |

The flow:
1. View checks `session["ims_unlocked"]` or `session["ims_protected_tab"] == key`
2. If not authenticated → store `request.get_full_path()` in `session["ims_next"]` → redirect to `/password/`
3. After correct password → `session["ims_unlocked"] = True` → redirect back
4. View consumes `ims_unlocked`, sets `ims_protected_tab` → user stays unlocked for that specific tab

Switching to a **different** protected tab requires re-authentication.
