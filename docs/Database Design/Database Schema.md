# Database Schema Documentation

## Overview

The IMS database uses **SQLite3** and is managed via Django ORM with 19 models organized into four groups:

1. **Core Entity Tables** — Distributor, Wallet, Factory, Product, Customer, CustomerDistributorAccount
2. **Factory Transaction Tables** — FactoryPurchaseBill, FactoryPurchaseBillItem, FactoryPay, FactoryReturn, FactoryReturnItem
3. **Customer Transaction Tables** — CustomerSalesBill, CustomerSalesBillItem, CustomerPay, CustomerReturn, CustomerReturnItem
4. **Supporting Tables** — Cost, Notification, EditLog

All primary keys use `BigAutoField` (64-bit auto-increment). All monetary fields use `DecimalField(max_digits=14, decimal_places=2)`.

---

## Entity Relationship Diagram

```mermaid
erDiagram
    Distributor ||--o{ Product : "owns"
    Distributor ||--o{ CustomerDistributorAccount : "has"
    Customer ||--o{ CustomerDistributorAccount : "has"

    Factory ||--o{ FactoryPurchaseBill : "receives"
    Factory ||--o{ FactoryPay : "receives"
    Factory ||--o{ FactoryReturn : "receives"

    FactoryPurchaseBill ||--o{ FactoryPurchaseBillItem : "contains"
    FactoryReturn ||--o{ FactoryReturnItem : "contains"

    Customer ||--o{ CustomerSalesBill : "buys"
    Customer ||--o{ CustomerPay : "pays"
    Customer ||--o{ CustomerReturn : "returns"

    Distributor ||--o{ CustomerSalesBill : "distributes"
    Distributor ||--o{ CustomerPay : "distributes"
    Distributor ||--o{ CustomerReturn : "distributes"

    CustomerSalesBill ||--o{ CustomerSalesBillItem : "contains"
    CustomerReturn ||--o{ CustomerReturnItem : "contains"

    Product ||--o{ FactoryPurchaseBillItem : "purchased"
    Product ||--o{ FactoryReturnItem : "returned_to_factory"
    Product ||--o{ CustomerSalesBillItem : "sold"
    Product ||--o{ CustomerReturnItem : "returned_by_customer"

    Wallet ||--o{ FactoryPay : "funds"
    Wallet ||--o{ CustomerPay : "receives"
    Wallet ||--o{ Cost : "pays"
```

---

## 1. Core Entity Tables

### 1.1 Distributor

**DB Table:** `Distributor`

| Field       | Type                | Constraints          | Description (Arabic)    |
| ----------- | ------------------- | -------------------- | ----------------------- |
| `id`        | BigAutoField        | PK                   | —                       |
| `name`      | CharField(255)      | UNIQUE, NOT NULL     | اسم الموزع              |
| `logo_path` | CharField(500)      | NULL, BLANK          | مسار اللوجو             |

**Relationships:**
- Has many `Product` (related_name: `products`)
- Has many `CustomerDistributorAccount` (related_name: `customer_accounts`)
- Has many `CustomerSalesBill` (related_name: `customer_sales_bills`)
- Has many `CustomerPay` (related_name: `customer_payments`)
- Has many `CustomerReturn` (related_name: `customer_returns`)

---

### 1.2 Wallet

**DB Table:** `Wallets`

| Field             | Type              | Constraints        | Description (Arabic)    |
| ----------------- | ----------------- | ------------------ | ----------------------- |
| `id`              | BigAutoField      | PK                 | —                       |
| `name`            | CharField(255)    | UNIQUE, NOT NULL   | اسم الخزنة              |
| `current_balance` | Decimal(14,2)     | DEFAULT 0.00       | الرصيد الحالي            |

**Relationships:**
- Has many `FactoryPay` (related_name: `factory_payments`)
- Has many `CustomerPay` (related_name: `customer_payments`)
- Has many `Cost` (related_name: `costs`)

---

### 1.3 Factory

**DB Table:** `Factories`

| Field                | Type              | Constraints        | Description (Arabic)    |
| -------------------- | ----------------- | ------------------ | ----------------------- |
| `id`                 | BigAutoField      | PK                 | —                       |
| `name`               | CharField(255)    | UNIQUE, NOT NULL   | اسم المصنع              |
| `current_balance`    | Decimal(14,2)     | DEFAULT 0.00       | الرصيد الحالي            |
| `current_quantity`   | IntegerField      | DEFAULT 0          | الكمية الحالية            |
| `last_purchase_date` | DateField         | NULL, BLANK        | تاريخ آخر شراء           |

**Relationships:**
- Has many `FactoryPurchaseBill` (related_name: `purchase_bills`)
- Has many `FactoryPay` (related_name: `payments`)
- Has many `FactoryReturn` (related_name: `returns`)

---

### 1.4 Product

**DB Table:** `Product`

| Field                   | Type              | Constraints              | Description (Arabic)           |
| ----------------------- | ----------------- | ------------------------ | ------------------------------ |
| `id`                    | BigAutoField      | PK                       | —                              |
| `name`                  | CharField(255)    | NOT NULL                 | اسم المنتج                      |
| `weighted_average_cost` | Decimal(14,2)     | DEFAULT 0.00             | متوسط التكلفة المرجح             |
| `selling_price`         | Decimal(14,2)     | DEFAULT 0.00             | سعر البيع                       |
| `available_quantity`    | IntegerField      | DEFAULT 0                | الكمية المتاحة                   |
| `low_stock_threshold`   | IntegerField      | DEFAULT 20               | حد المخزون المنخفض               |
| `distributor_id`        | FK → Distributor  | PROTECT, NOT NULL        | الموزع                          |

**Relationships:**
- Belongs to `Distributor` (FK, on_delete=PROTECT)
- Has many `FactoryPurchaseBillItem` (related_name: `factory_purchase_items`)
- Has many `FactoryReturnItem` (related_name: `factory_return_items`)
- Has many `CustomerSalesBillItem` (related_name: `customer_sales_items`)
- Has many `CustomerReturnItem` (related_name: `customer_return_items`)

---

### 1.5 Customer

**DB Table:** `Customer`

| Field  | Type           | Constraints        | Description (Arabic) |
| ------ | -------------- | ------------------ | -------------------- |
| `id`   | BigAutoField   | PK                 | —                    |
| `name` | CharField(255) | UNIQUE, NOT NULL   | اسم العميل            |

**Relationships:**
- Has many `CustomerDistributorAccount` (related_name: `distributor_accounts`)
- Has many `CustomerSalesBill` (related_name: `sales_bills`)
- Has many `CustomerPay` (related_name: `payments`)
- Has many `CustomerReturn` (related_name: `returns`)

---

### 1.6 CustomerDistributorAccount

**DB Table:** `Customer_Distributor_Accounts`

| Field               | Type              | Constraints                     | Description (Arabic) |
| ------------------- | ----------------- | ------------------------------- | -------------------- |
| `id`                | BigAutoField      | PK                              | —                    |
| `customer_id`       | FK → Customer     | PROTECT                         | العميل                |
| `distributor_id`    | FK → Distributor  | PROTECT                         | الموزع                |
| `current_balance`   | Decimal(14,2)     | DEFAULT 0.00                    | الرصيد الحالي          |
| `current_quantity`  | IntegerField      | DEFAULT 0                       | الكمية الحالية          |
| `last_payment_date` | DateField         | NULL, BLANK                     | تاريخ آخر دفعة         |

**Constraints:**
- `unique_together: [customer, distributor]` — one account per customer per distributor

---

## 2. Factory Transaction Tables

All factory transactions include **ledger fields** (`balance_before`, `balance_after`) that are automatically maintained by the balance cascade service.

### 2.1 FactoryPurchaseBill

**DB Table:** `Factory_Purchases_Bills`  
**Ordering:** `["-date", "-pk"]`

| Field            | Type             | Constraints   | Description (Arabic) |
| ---------------- | ---------------- | ------------- | -------------------- |
| `id`             | BigAutoField     | PK            | —                    |
| `date`           | DateField        | NOT NULL      | التاريخ               |
| `total_amount`   | Decimal(14,2)    | NOT NULL      | المبلغ الإجمالي         |
| `is_paid`        | BooleanField     | DEFAULT False | مدفوعة                |
| `balance_before` | Decimal(14,2)    | NOT NULL      | الرصيد قبل             |
| `balance_after`  | Decimal(14,2)    | NOT NULL      | الرصيد بعد             |
| `factory_id`     | FK → Factory     | PROTECT       | المصنع                |

**Business Rule:** If `is_paid=True` (cash), the purchase does NOT increase `Factory.current_balance`. If `is_paid=False` (credit/آجل), it increases the balance.

---

### 2.2 FactoryPurchaseBillItem

**DB Table:** `Factory_Purchases_Bill_Items`

| Field               | Type                        | Constraints   | Description (Arabic) |
| ------------------- | --------------------------- | ------------- | -------------------- |
| `id`                | BigAutoField                | PK            | —                    |
| `quantity`          | IntegerField                | NOT NULL      | الكمية                |
| `price_per_item`    | Decimal(14,2)               | NOT NULL      | سعر الوحدة            |
| `discount_per_item` | Decimal(14,2)               | DEFAULT 0.00  | الخصم لكل وحدة         |
| `bill_id`           | FK → FactoryPurchaseBill    | CASCADE       | الفاتورة              |
| `product_id`        | FK → Product                | PROTECT       | المنتج                |

**Note:** `on_delete=CASCADE` — deleting a bill deletes all its items.

---

### 2.3 FactoryPay

**DB Table:** `Factory_Pays`  
**Ordering:** `["-date", "-pk"]`

| Field            | Type             | Constraints   | Description (Arabic) |
| ---------------- | ---------------- | ------------- | -------------------- |
| `id`             | BigAutoField     | PK            | —                    |
| `amount_paid`    | Decimal(14,2)    | NOT NULL      | المبلغ المدفوع         |
| `date`           | DateField        | NOT NULL      | التاريخ               |
| `balance_before` | Decimal(14,2)    | NOT NULL      | الرصيد قبل             |
| `balance_after`  | Decimal(14,2)    | NOT NULL      | الرصيد بعد             |
| `factory_id`     | FK → Factory     | PROTECT       | المصنع                |
| `wallet_id`      | FK → Wallet      | PROTECT       | الخزنة                |

**Business Rule:** Payment decreases both `Factory.current_balance` and `Wallet.current_balance`.

---

### 2.4 FactoryReturn

**DB Table:** `Factory_Returns`  
**Ordering:** `["-date", "-pk"]`

| Field            | Type             | Constraints   | Description (Arabic) |
| ---------------- | ---------------- | ------------- | -------------------- |
| `id`             | BigAutoField     | PK            | —                    |
| `date`           | DateField        | NOT NULL      | التاريخ               |
| `total_amount`   | Decimal(14,2)    | NOT NULL      | المبلغ الإجمالي         |
| `balance_before` | Decimal(14,2)    | NOT NULL      | الرصيد قبل             |
| `balance_after`  | Decimal(14,2)    | NOT NULL      | الرصيد بعد             |
| `factory_id`     | FK → Factory     | PROTECT       | المصنع                |
| `reason`         | TextField        | NULL, BLANK   | السبب                 |

---

### 2.5 FactoryReturnItem

**DB Table:** `Factory_Return_Items`

| Field              | Type                   | Constraints   | Description (Arabic)    |
| ------------------ | ---------------------- | ------------- | ----------------------- |
| `id`               | BigAutoField           | PK            | —                       |
| `quantity`         | IntegerField           | NOT NULL      | الكمية                   |
| `price_at_return`  | Decimal(14,2)          | NOT NULL      | السعر عند الإرجاع         |
| `factory_return_id`| FK → FactoryReturn     | CASCADE       | المرتجع                  |
| `product_id`       | FK → Product           | PROTECT       | المنتج                   |

---

## 3. Customer Transaction Tables

Customer transactions are **scoped by distributor** — each transaction references both a `customer_id` and a `distributor_id`. All include ledger fields.

### 3.1 CustomerSalesBill

**DB Table:** `Customer_Sales_Bills`  
**Ordering:** `["-date", "-pk"]`

| Field            | Type              | Constraints   | Description (Arabic) |
| ---------------- | ----------------- | ------------- | -------------------- |
| `id`             | BigAutoField      | PK            | —                    |
| `date`           | DateField         | NOT NULL      | التاريخ               |
| `total_amount`   | Decimal(14,2)     | NOT NULL      | المبلغ الإجمالي         |
| `is_paid`        | BooleanField      | DEFAULT False | مدفوعة                |
| `balance_before` | Decimal(14,2)     | NOT NULL      | الرصيد قبل             |
| `balance_after`  | Decimal(14,2)     | NOT NULL      | الرصيد بعد             |
| `customer_id`    | FK → Customer     | PROTECT       | العميل                |
| `distributor_id` | FK → Distributor  | PROTECT       | الموزع                |

**Business Rule:** If `is_paid=True` (cash), the sale does NOT increase `CustomerDistributorAccount.current_balance`. If `is_paid=False` (credit), it does.

---

### 3.2 CustomerSalesBillItem

**DB Table:** `Customer_Sales_Bill_Items`

| Field               | Type                      | Constraints   | Description (Arabic) |
| ------------------- | ------------------------- | ------------- | -------------------- |
| `id`                | BigAutoField              | PK            | —                    |
| `quantity`          | IntegerField              | NOT NULL      | الكمية                |
| `price_per_item`    | Decimal(14,2)             | NOT NULL      | سعر الوحدة            |
| `discount_per_item` | Decimal(14,2)             | DEFAULT 0.00  | الخصم لكل وحدة         |
| `product_id`        | FK → Product              | PROTECT       | المنتج                |
| `bill_id`           | FK → CustomerSalesBill    | CASCADE       | الفاتورة              |

---

### 3.3 CustomerPay

**DB Table:** `Customer_Pays`  
**Ordering:** `["-date", "-pk"]`

| Field            | Type              | Constraints   | Description (Arabic) |
| ---------------- | ----------------- | ------------- | -------------------- |
| `id`             | BigAutoField      | PK            | —                    |
| `date`           | DateField         | NOT NULL      | التاريخ               |
| `amount_paid`    | Decimal(14,2)     | NOT NULL      | المبلغ المدفوع         |
| `balance_before` | Decimal(14,2)     | NOT NULL      | الرصيد قبل             |
| `balance_after`  | Decimal(14,2)     | NOT NULL      | الرصيد بعد             |
| `wallet_id`      | FK → Wallet       | PROTECT       | الخزنة                |
| `customer_id`    | FK → Customer     | PROTECT       | العميل                |
| `distributor_id` | FK → Distributor  | PROTECT       | الموزع                |

**Business Rule:** Customer payment decreases `CustomerDistributorAccount.current_balance` and increases `Wallet.current_balance`.

---

### 3.4 CustomerReturn

**DB Table:** `Customer_Returns`  
**Ordering:** `["-date", "-pk"]`

| Field            | Type              | Constraints   | Description (Arabic) |
| ---------------- | ----------------- | ------------- | -------------------- |
| `id`             | BigAutoField      | PK            | —                    |
| `date`           | DateField         | NOT NULL      | التاريخ               |
| `total_amount`   | Decimal(14,2)     | NOT NULL      | المبلغ الإجمالي         |
| `balance_before` | Decimal(14,2)     | NOT NULL      | الرصيد قبل             |
| `balance_after`  | Decimal(14,2)     | NOT NULL      | الرصيد بعد             |
| `customer_id`    | FK → Customer     | PROTECT       | العميل                |
| `distributor_id` | FK → Distributor  | PROTECT       | الموزع                |
| `reason`         | TextField         | NULL, BLANK   | السبب                 |

---

### 3.5 CustomerReturnItem

**DB Table:** `Customer_Return_Items`

| Field               | Type                    | Constraints   | Description (Arabic)    |
| ------------------- | ----------------------- | ------------- | ----------------------- |
| `id`                | BigAutoField            | PK            | —                       |
| `price_at_return`   | Decimal(14,2)           | NOT NULL      | السعر عند الإرجاع         |
| `quantity`          | IntegerField            | NOT NULL      | الكمية                   |
| `customer_return_id`| FK → CustomerReturn     | CASCADE       | المرتجع                  |
| `product_id`        | FK → Product            | PROTECT       | المنتج                   |

---

## 4. Supporting Tables

### 4.1 Cost

**DB Table:** `Costs`  
**Ordering:** `["-date", "-pk"]`

| Field         | Type             | Constraints   | Description (Arabic) |
| ------------- | ---------------- | ------------- | -------------------- |
| `id`          | BigAutoField     | PK            | —                    |
| `amount`      | Decimal(14,2)    | NOT NULL      | المبلغ                |
| `date`        | DateField        | NOT NULL      | التاريخ               |
| `description` | TextField        | NOT NULL      | الوصف                 |
| `wallet_id`   | FK → Wallet      | PROTECT       | الخزنة                |

**Business Rule:** Adding a cost decreases `Wallet.current_balance`.

---

### 4.2 Notification

**DB Table:** `Notifications`  
**Ordering:** `["-date", "-pk"]`

| Field          | Type             | Constraints                  | Description (Arabic) |
| -------------- | ---------------- | ---------------------------- | -------------------- |
| `id`           | BigAutoField     | PK                           | —                    |
| `date`         | DateField        | NOT NULL                     | التاريخ               |
| `message`      | TextField        | NOT NULL                     | الرسالة               |
| `status`       | CharField(20)    | choices: unseen/seen         | الحالة                |
| `type`         | CharField(50)    | choices: see below           | النوع                 |
| `reference_id` | IntegerField     | NULL, BLANK                  | معرف المرجع            |

**Notification Types:**
| Value            | Arabic Label   | Description                        |
| ---------------- | -------------- | ---------------------------------- |
| `low_stock`      | مخزون منخفض     | Product below `low_stock_threshold` |
| `stale_factory`  | مصنع متوقف      | No purchase from factory in 7+ days |
| `late_payment`   | تأخر دفع        | Customer overdue by 1+ weeks        |
| `general`        | عام             | General purpose notification         |

**`reference_id` points to:**
- `low_stock` → `Product.pk`
- `stale_factory` → `Factory.pk`
- `late_payment` → `CustomerDistributorAccount.pk`

---

### 4.3 EditLog

**DB Table:** `Edit_Log`  
**Ordering:** `["-edit_date", "-pk"]`

| Field        | Type             | Constraints   | Description (Arabic) |
| ------------ | ---------------- | ------------- | -------------------- |
| `id`         | BigAutoField     | PK            | —                    |
| `table_name` | CharField(255)   | NOT NULL      | اسم الجدول            |
| `record_id`  | IntegerField     | NOT NULL      | معرف السجل            |
| `field_name` | CharField(255)   | NOT NULL      | اسم الحقل             |
| `old_value`  | TextField        | NULL, BLANK   | القيمة القديمة          |
| `new_value`  | TextField        | NULL, BLANK   | القيمة الجديدة          |
| `edit_date`  | DateField        | NOT NULL      | تاريخ التعديل           |

**Purpose:** Field-level audit trail for all edit operations. Created by `core/services/edit_logger.py`.

---

## 5. Foreign Key Policy Summary

| Relationship Type          | on_delete   | Rationale                                           |
| -------------------------- | ----------- | --------------------------------------------------- |
| Entity → Entity            | `PROTECT`   | Cannot delete a distributor/customer/factory in use  |
| Transaction → Entity       | `PROTECT`   | Cannot delete an entity with existing transactions   |
| Bill Item → Parent Bill    | `CASCADE`   | Deleting a bill removes all its line items           |
| Return Item → Parent Return| `CASCADE`   | Deleting a return removes all its line items         |

---

## 6. Custom `db_table` Name Mapping

| Django Model                  | Actual DB Table Name              |
| ----------------------------- | --------------------------------- |
| `Distributor`                 | `Distributor`                     |
| `Wallet`                      | `Wallets`                         |
| `Factory`                     | `Factories`                       |
| `Product`                     | `Product`                         |
| `Customer`                    | `Customer`                        |
| `CustomerDistributorAccount`  | `Customer_Distributor_Accounts`   |
| `FactoryPurchaseBill`         | `Factory_Purchases_Bills`         |
| `FactoryPurchaseBillItem`     | `Factory_Purchases_Bill_Items`    |
| `FactoryPay`                  | `Factory_Pays`                    |
| `FactoryReturn`               | `Factory_Returns`                 |
| `FactoryReturnItem`           | `Factory_Return_Items`            |
| `CustomerSalesBill`           | `Customer_Sales_Bills`            |
| `CustomerSalesBillItem`       | `Customer_Sales_Bill_Items`       |
| `CustomerPay`                 | `Customer_Pays`                   |
| `CustomerReturn`              | `Customer_Returns`                |
| `CustomerReturnItem`          | `Customer_Return_Items`           |
| `Cost`                        | `Costs`                           |
| `Notification`                | `Notifications`                   |
| `EditLog`                     | `Edit_Log`                        |

These custom names match the original desktop application's database schema for backward compatibility.
