# Inventory Module Documentation

## Overview

The Inventory module provides two views:
1. **Inventory Details** — A searchable product list filtered by distributor
2. **Inventory Dashboard** — Sales analytics and profit calculations (password protected)

---

## Module Navigation

**Entry Point:** `controller/Inventory/inventory_controller.py` → `InventoryController`

The `InventoryView` dynamically generates navigation buttons based on existing distributors:

| Button | Source | Controller |
|--------|--------|-----------|
| كل الموزعين (All Distributors) | Hardcoded | `InventoryDetailsController(title="كل الموزعين")` |
| [Distributor 1 name] | From DB | `InventoryDetailsController(title=distributor_name)` |
| [Distributor 2 name] | From DB | `InventoryDetailsController(title=distributor_name)` |
| ... | ... | ... |
| الرئيسية (Dashboard) | Hardcoded | `InventoryDashboardController` (password protected) |

---

## 1. Inventory Details Page

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/Inventory/inventory_details_view.py` | `InventoryDetailsView` |
| Controller | `controller/Inventory/inventory_details_controller.py` | `InventoryDetailsController` |
| Model | `model/Inventory/inventory_details_model.py` | `InventoryDetailsModel` |

### UI Features
- **Search bar** with right-aligned Arabic text input (`justify='right'`)
- **Treeview** displaying: product name, available quantity, selling price
- Treeview columns use `anchor='center'`
- Search uses SQL `LIKE` with sanitized input (strips `%` and `_` wildcards)

### Data Flow
- When tab is "كل الموزعين": `model.get_products_info()` returns all products
- When tab is a specific distributor: `model.get_products_info(distributor)` filters by distributor name via JOIN
- Search: `model.search_product(query, distributor)` with LIKE pattern

### Model Methods
| Method | Description |
|--------|-------------|
| `get_products_info(distributor=None)` | Returns `(name, available_quantity, selling_price)` for all or filtered products |
| `search_product(product_code, distributor=None)` | LIKE search by product name, optionally filtered by distributor |

---

## 2. Inventory Dashboard Page

### Files
| Layer | File | Class |
|-------|------|-------|
| View | `view/Inventory/inventory_dashboard_view.py` | `InventoryDashboardView` |
| Controller | `controller/Inventory/inventory_dashboard_controller.py` | `InventoryDashboardController` |
| Model | `model/Inventory/inventory_dashboard_model.py` | `InventoryDashboardModel` |

### Password Protection
Accessing the Dashboard requires the app password, same as account pages.

### UI Features
Two main analytical sections:

#### Sales Analytics Table (Tree 1)
- Shows each product's total sales quantity for a selected period
- Sortable columns: product name, quantity sold
- Periods: weekly (اسبوعيا), monthly (شهريا), yearly (سنويا)
- Filterable by distributor

#### Profit Summary Table (Tree 2)
- Shows financial summary for the selected period:
  - الشراء (Purchases total)
  - البيع (Sales total)
  - التكاليف الاضافية (Extra Costs total)
  - المجموع (Net profit: Sales - Purchases - Extra Costs)
- Same period/distributor filter controls

### Model Methods

| Method | Description |
|--------|-------------|
| `get_product_sales_by_period(period_type, distributor)` | Aggregates `Customer_Sales_Bill_Items.quantity` grouped by product, filtered by date range and distributor |
| `get_profit(period_type, distributor)` | Calculates purchase total, sales total, extra costs, and net profit for a date range |
| `get_distributors()` | Returns all distributor names for filter dropdown |

### Date Range Calculation
The period type determines the start date:
- **اسبوعيا (Weekly):** Monday of current week at 00:00:00
- **شهريا (Monthly):** 1st of current month at 00:00:00
- **سنويا (Yearly):** January 1st of current year at 00:00:00

End date is always `datetime.now()` (to the second).

### Profit Formula
```
Net Profit = Sales Revenue − (Purchase Cost + Additional Costs)
```

**Note:** Purchase cost is the total from `Factory_Purchases_Bills.total_amount` (not filtered by distributor, since purchases are factory-scoped not distributor-scoped). Sales and costs are filtered by distributor when a specific one is selected.

---

## InventoryModel (Base)

### File
`model/Inventory/inventory_model.py` → `InventoryModel`

A minimal base model used by `InventoryController` to fetch distributor names for the tab buttons:

```python
def get_distributors(self):
    """Returns list of distributor names."""
```
