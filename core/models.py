from django.db import models


# =====================================================================
# 1. Core Entity Tables
# =====================================================================

class Distributor(models.Model):
    name = models.CharField(
        max_length=255, unique=True, verbose_name="اسم الموزع"
    )
    logo_path = models.CharField(
        max_length=500, blank=True, null=True, verbose_name="مسار اللوجو"
    )

    class Meta:
        db_table = "Distributor"
        verbose_name = "موزع"
        verbose_name_plural = "الموزعين"

    def __str__(self):
        return self.name


class Wallet(models.Model):
    name = models.CharField(
        max_length=255, unique=True, verbose_name="اسم الخزنة"
    )
    current_balance = models.DecimalField(
        max_digits=14, decimal_places=2, default=0.00,
        verbose_name="الرصيد الحالي",
    )

    class Meta:
        db_table = "Wallets"
        verbose_name = "خزنة"
        verbose_name_plural = "الخزن"

    def __str__(self):
        return self.name


class Factory(models.Model):
    name = models.CharField(
        max_length=255, unique=True, verbose_name="اسم المصنع"
    )
    current_balance = models.DecimalField(
        max_digits=14, decimal_places=2, default=0.00,
        verbose_name="الرصيد الحالي",
    )
    current_quantity = models.IntegerField(
        default=0, verbose_name="الكمية الحالية"
    )
    last_purchase_date = models.DateField(
        blank=True, null=True, verbose_name="تاريخ آخر شراء"
    )

    class Meta:
        db_table = "Factories"
        verbose_name = "مصنع"
        verbose_name_plural = "المصانع"

    def __str__(self):
        return self.name


class Product(models.Model):
    name = models.CharField(max_length=255, verbose_name="اسم المنتج")
    weighted_average_cost = models.DecimalField(
        max_digits=14, decimal_places=2, default=0.00,
        verbose_name="متوسط التكلفة المرجح",
    )
    selling_price = models.DecimalField(
        max_digits=14, decimal_places=2, default=0.00,
        verbose_name="سعر البيع",
    )
    available_quantity = models.IntegerField(
        default=0, verbose_name="الكمية المتاحة"
    )
    low_stock_threshold = models.IntegerField(
        default=20, verbose_name="حد المخزون المنخفض"
    )
    distributor = models.ForeignKey(
        Distributor,
        on_delete=models.PROTECT,
        related_name="products",
        verbose_name="الموزع",
    )

    class Meta:
        db_table = "Product"
        verbose_name = "منتج"
        verbose_name_plural = "المنتجات"

    def __str__(self):
        return self.name


class Customer(models.Model):
    name = models.CharField(
        max_length=255, unique=True, verbose_name="اسم العميل"
    )

    class Meta:
        db_table = "Customer"
        verbose_name = "عميل"
        verbose_name_plural = "العملاء"

    def __str__(self):
        return self.name


class CustomerDistributorAccount(models.Model):
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="distributor_accounts",
        verbose_name="العميل",
    )
    distributor = models.ForeignKey(
        Distributor,
        on_delete=models.PROTECT,
        related_name="customer_accounts",
        verbose_name="الموزع",
    )
    current_balance = models.DecimalField(
        max_digits=14, decimal_places=2, default=0.00,
        verbose_name="الرصيد الحالي",
    )
    current_quantity = models.IntegerField(
        default=0, verbose_name="الكمية الحالية"
    )
    last_payment_date = models.DateField(
        blank=True, null=True, verbose_name="تاريخ آخر دفعة"
    )

    class Meta:
        db_table = "Customer_Distributor_Accounts"
        verbose_name = "حساب عميل-موزع"
        verbose_name_plural = "حسابات العملاء-الموزعين"
        unique_together = [["customer", "distributor"]]

    def __str__(self):
        return f"{self.customer.name} ↔ {self.distributor.name}"


# =====================================================================
# 2. Factory Transaction Tables (with Ledger Fields)
# =====================================================================

class FactoryPurchaseBill(models.Model):
    date = models.DateField(verbose_name="التاريخ")
    total_amount = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="المبلغ الإجمالي"
    )
    is_paid = models.BooleanField(default=False, verbose_name="مدفوعة")
    balance_before = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="الرصيد قبل"
    )
    balance_after = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="الرصيد بعد"
    )
    factory = models.ForeignKey(
        Factory,
        on_delete=models.PROTECT,
        related_name="purchase_bills",
        verbose_name="المصنع",
    )

    class Meta:
        db_table = "Factory_Purchases_Bills"
        verbose_name = "فاتورة شراء مصنع"
        verbose_name_plural = "فواتير شراء المصانع"
        ordering = ["-date", "-pk"]

    def __str__(self):
        return f"فاتورة #{self.pk} – {self.factory.name}"


class FactoryPurchaseBillItem(models.Model):
    quantity = models.IntegerField(verbose_name="الكمية")
    price_per_item = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="سعر الوحدة"
    )
    discount_per_item = models.DecimalField(
        max_digits=14, decimal_places=2, default=0.00,
        verbose_name="الخصم لكل وحدة",
    )
    bill = models.ForeignKey(
        FactoryPurchaseBill,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="الفاتورة",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="factory_purchase_items",
        verbose_name="المنتج",
    )

    class Meta:
        db_table = "Factory_Purchases_Bill_Items"
        verbose_name = "بند فاتورة شراء مصنع"
        verbose_name_plural = "بنود فواتير شراء المصانع"

    def __str__(self):
        return f"{self.product.name} × {self.quantity}"


class FactoryPay(models.Model):
    amount_paid = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="المبلغ المدفوع"
    )
    date = models.DateField(verbose_name="التاريخ")
    balance_before = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="الرصيد قبل"
    )
    balance_after = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="الرصيد بعد"
    )
    factory = models.ForeignKey(
        Factory,
        on_delete=models.PROTECT,
        related_name="payments",
        verbose_name="المصنع",
    )
    wallet = models.ForeignKey(
        Wallet,
        on_delete=models.PROTECT,
        related_name="factory_payments",
        verbose_name="الخزنة",
    )

    class Meta:
        db_table = "Factory_Pays"
        verbose_name = "دفعة مصنع"
        verbose_name_plural = "دفعات المصانع"
        ordering = ["-date", "-pk"]

    def __str__(self):
        return f"دفعة #{self.pk} – {self.factory.name}"


class FactoryReturn(models.Model):
    date = models.DateField(verbose_name="التاريخ")
    total_amount = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="المبلغ الإجمالي"
    )
    balance_before = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="الرصيد قبل"
    )
    balance_after = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="الرصيد بعد"
    )
    factory = models.ForeignKey(
        Factory,
        on_delete=models.PROTECT,
        related_name="returns",
        verbose_name="المصنع",
    )
    reason = models.TextField(blank=True, null=True, verbose_name="السبب")

    class Meta:
        db_table = "Factory_Returns"
        verbose_name = "مرتجع مصنع"
        verbose_name_plural = "مرتجعات المصانع"
        ordering = ["-date", "-pk"]

    def __str__(self):
        return f"مرتجع #{self.pk} – {self.factory.name}"


class FactoryReturnItem(models.Model):
    quantity = models.IntegerField(verbose_name="الكمية")
    price_at_return = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="السعر عند الإرجاع"
    )
    factory_return = models.ForeignKey(
        FactoryReturn,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="المرتجع",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="factory_return_items",
        verbose_name="المنتج",
    )

    class Meta:
        db_table = "Factory_Return_Items"
        verbose_name = "بند مرتجع مصنع"
        verbose_name_plural = "بنود مرتجعات المصانع"

    def __str__(self):
        return f"{self.product.name} × {self.quantity}"


# =====================================================================
# 3. Customer Transaction Tables (with Ledger Fields)
# =====================================================================

class CustomerSalesBill(models.Model):
    date = models.DateField(verbose_name="التاريخ")
    total_amount = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="المبلغ الإجمالي"
    )
    is_paid = models.BooleanField(default=False, verbose_name="مدفوعة")
    balance_before = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="الرصيد قبل"
    )
    balance_after = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="الرصيد بعد"
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="sales_bills",
        verbose_name="العميل",
    )
    distributor = models.ForeignKey(
        Distributor,
        on_delete=models.PROTECT,
        related_name="customer_sales_bills",
        verbose_name="الموزع",
    )

    class Meta:
        db_table = "Customer_Sales_Bills"
        verbose_name = "فاتورة مبيعات عميل"
        verbose_name_plural = "فواتير مبيعات العملاء"
        ordering = ["-date", "-pk"]

    def __str__(self):
        return f"فاتورة #{self.pk} – {self.customer.name}"


class CustomerSalesBillItem(models.Model):
    quantity = models.IntegerField(verbose_name="الكمية")
    price_per_item = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="سعر الوحدة"
    )
    discount_per_item = models.DecimalField(
        max_digits=14, decimal_places=2, default=0.00,
        verbose_name="الخصم لكل وحدة",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="customer_sales_items",
        verbose_name="المنتج",
    )
    bill = models.ForeignKey(
        CustomerSalesBill,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="الفاتورة",
    )

    class Meta:
        db_table = "Customer_Sales_Bill_Items"
        verbose_name = "بند فاتورة مبيعات عميل"
        verbose_name_plural = "بنود فواتير مبيعات العملاء"

    def __str__(self):
        return f"{self.product.name} × {self.quantity}"


class CustomerPay(models.Model):
    date = models.DateField(verbose_name="التاريخ")
    amount_paid = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="المبلغ المدفوع"
    )
    balance_before = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="الرصيد قبل"
    )
    balance_after = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="الرصيد بعد"
    )
    wallet = models.ForeignKey(
        Wallet,
        on_delete=models.PROTECT,
        related_name="customer_payments",
        verbose_name="الخزنة",
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="payments",
        verbose_name="العميل",
    )
    distributor = models.ForeignKey(
        Distributor,
        on_delete=models.PROTECT,
        related_name="customer_payments",
        verbose_name="الموزع",
    )

    class Meta:
        db_table = "Customer_Pays"
        verbose_name = "دفعة عميل"
        verbose_name_plural = "دفعات العملاء"
        ordering = ["-date", "-pk"]

    def __str__(self):
        return f"دفعة #{self.pk} – {self.customer.name}"


class CustomerReturn(models.Model):
    date = models.DateField(verbose_name="التاريخ")
    total_amount = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="المبلغ الإجمالي"
    )
    balance_before = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="الرصيد قبل"
    )
    balance_after = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="الرصيد بعد"
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="returns",
        verbose_name="العميل",
    )
    distributor = models.ForeignKey(
        Distributor,
        on_delete=models.PROTECT,
        related_name="customer_returns",
        verbose_name="الموزع",
    )
    reason = models.TextField(blank=True, null=True, verbose_name="السبب")

    class Meta:
        db_table = "Customer_Returns"
        verbose_name = "مرتجع عميل"
        verbose_name_plural = "مرتجعات العملاء"
        ordering = ["-date", "-pk"]

    def __str__(self):
        return f"مرتجع #{self.pk} – {self.customer.name}"


class CustomerReturnItem(models.Model):
    price_at_return = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="السعر عند الإرجاع"
    )
    quantity = models.IntegerField(verbose_name="الكمية")
    customer_return = models.ForeignKey(
        CustomerReturn,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="المرتجع",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="customer_return_items",
        verbose_name="المنتج",
    )

    class Meta:
        db_table = "Customer_Return_Items"
        verbose_name = "بند مرتجع عميل"
        verbose_name_plural = "بنود مرتجعات العملاء"

    def __str__(self):
        return f"{self.product.name} × {self.quantity}"


# =====================================================================
# 4. General & Supporting Tables
# =====================================================================

class Cost(models.Model):
    amount = models.DecimalField(
        max_digits=14, decimal_places=2, verbose_name="المبلغ"
    )
    date = models.DateField(verbose_name="التاريخ")
    description = models.TextField(verbose_name="الوصف")
    wallet = models.ForeignKey(
        Wallet,
        on_delete=models.PROTECT,
        related_name="costs",
        verbose_name="الخزنة",
    )

    class Meta:
        db_table = "Costs"
        verbose_name = "مصروف"
        verbose_name_plural = "المصروفات"
        ordering = ["-date", "-pk"]

    def __str__(self):
        return f"{self.description[:40]} – {self.amount}"


class Notification(models.Model):
    class Status(models.TextChoices):
        UNSEEN = "unseen", "غير مقروء"
        SEEN = "seen", "مقروء"

    class Type(models.TextChoices):
        LOW_STOCK = "low_stock", "مخزون منخفض"
        STALE_FACTORY = "stale_factory", "مصنع متوقف"
        LATE_PAYMENT = "late_payment", "تأخر دفع"
        GENERAL = "general", "عام"

    date = models.DateField(verbose_name="التاريخ")
    message = models.TextField(verbose_name="الرسالة")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.UNSEEN,
        verbose_name="الحالة",
    )
    type = models.CharField(
        max_length=50, choices=Type.choices, verbose_name="النوع"
    )
    reference_id = models.IntegerField(
        blank=True, null=True, verbose_name="معرف المرجع"
    )

    class Meta:
        db_table = "Notifications"
        verbose_name = "إشعار"
        verbose_name_plural = "الإشعارات"
        ordering = ["-date", "-pk"]

    def __str__(self):
        return f"[{self.get_status_display()}] {self.message[:50]}"


class EditLog(models.Model):
    table_name = models.CharField(max_length=255, verbose_name="اسم الجدول")
    record_id = models.IntegerField(verbose_name="معرف السجل")
    field_name = models.CharField(max_length=255, verbose_name="اسم الحقل")
    old_value = models.TextField(blank=True, null=True, verbose_name="القيمة القديمة")
    new_value = models.TextField(blank=True, null=True, verbose_name="القيمة الجديدة")
    edit_date = models.DateField(verbose_name="تاريخ التعديل")

    class Meta:
        db_table = "Edit_Log"
        verbose_name = "سجل تعديل"
        verbose_name_plural = "سجلات التعديل"
        ordering = ["-edit_date", "-pk"]

    def __str__(self):
        return f"{self.table_name}.{self.field_name} #{self.record_id}"
