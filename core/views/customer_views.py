"""Customer module views: sales, payment, return, accounts."""

import json
import logging
from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import transaction
from django.db.models import Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.models import (
    Customer,
    CustomerDistributorAccount,
    CustomerPay,
    CustomerReturn,
    CustomerReturnItem,
    CustomerSalesBill,
    CustomerSalesBillItem,
    Distributor,
    Product,
    Wallet,
)
from core.services.balance_cascade import cascade_customer_balances
from core.services.edit_logger import log_edits
from core.services.wac_recalculator import recalculate_product_wac_and_quantity

logger = logging.getLogger(__name__)

CUSTOMER_TABS = ["sales", "payment", "return", "accounts"]


def _customer_redirect(dist_id, tab="sales"):
    """Redirect to the customer module preserving the active tab."""
    return redirect(f"{reverse('core:customer_module', args=[dist_id])}?tab={tab}")


# =====================================================================
# Distributor Selection (gatekeeper)
# =====================================================================


def customer_select_distributor(request):
    """Show distributor cards for entering the customer module."""
    distributors = Distributor.objects.order_by("name")
    return render(request, "core/customer/select_distributor.html", {"distributors": distributors})


# =====================================================================
# Module entry point  (GET only — all POSTs go to dedicated URLs)
# =====================================================================


def customer_module(request, dist_id):
    """Single-page customer module with tab switching via ?tab=."""
    distributor = get_object_or_404(Distributor, pk=dist_id)
    tab = request.GET.get("tab", "sales")
    if tab not in CUSTOMER_TABS:
        tab = "sales"

    # Password gate for accounts tab
    if tab == "accounts":
        _tab_key = f"customer_accounts_{dist_id}"
        if not (request.session.get("ims_unlocked") or request.session.get("ims_protected_tab") == _tab_key):
            request.session["ims_next"] = request.get_full_path()
            return redirect("core:password_gate")
        request.session.pop("ims_unlocked", None)
        request.session["ims_protected_tab"] = _tab_key
    else:
        request.session.pop("ims_protected_tab", None)

    ctx = {"active_tab": tab, "tabs": CUSTOMER_TABS, "distributor": distributor}

    customers_qs = Customer.objects.filter(
        distributor_accounts__distributor=distributor
    ).distinct().order_by("name")

    if tab == "sales":
        ctx["customers"] = customers_qs
    elif tab == "payment":
        ctx["customers"] = customers_qs
        ctx["wallets"] = Wallet.objects.order_by("name")
    elif tab == "return":
        ctx["customers"] = customers_qs
    elif tab == "accounts":
        q = request.GET.get("q", "").strip()
        accounts = CustomerDistributorAccount.objects.filter(
            distributor=distributor
        ).select_related("customer").order_by("customer__name")
        if q:
            accounts = accounts.filter(customer__name__icontains=q)
        ctx["accounts"] = accounts
        ctx["q"] = q

    return render(request, "core/customer/module.html", ctx)


@require_POST
@transaction.atomic
def customer_save_sales(request, dist_id):
    """Save a customer sales bill with items."""
    distributor = get_object_or_404(Distributor, pk=dist_id)
    customer_id = request.POST.get("customer_id")
    bill_date = request.POST.get("date", str(date.today()))
    is_paid = request.POST.get("is_paid") == "1"
    items_json = request.POST.get("items", "[]")

    try:
        items = json.loads(items_json)
    except (json.JSONDecodeError, TypeError):
        messages.error(request, "بيانات الأصناف غير صالحة.")
        return _customer_redirect(dist_id, "sales")

    if not items:
        messages.error(request, "يرجى إضافة صنف واحد على الأقل.")
        return _customer_redirect(dist_id, "sales")

    customer = get_object_or_404(Customer, pk=customer_id)
    account = get_object_or_404(
        CustomerDistributorAccount.objects.select_for_update(),
        customer=customer,
        distributor=distributor,
    )

    total_amount = Decimal("0")
    total_qty = 0
    parsed_items = []

    for item in items:
        try:
            qty = int(item["quantity"])
            price = Decimal(str(item["price"]))
            discount = Decimal(str(item.get("discount", "0")))
            product_name = item["product_name"].strip()
        except (KeyError, ValueError, InvalidOperation):
            messages.error(request, "بيانات أحد الأصناف غير صالحة.")
            return _customer_redirect(dist_id, "sales")

        product = Product.objects.filter(
            name=product_name, distributor=distributor
        ).first()
        if not product:
            messages.error(request, f"المنتج '{product_name}' غير موجود.")
            return _customer_redirect(dist_id, "sales")

        if product.available_quantity < qty:
            messages.error(
                request,
                f"الكمية المتاحة من '{product_name}' ({product.available_quantity}) "
                f"أقل من الكمية المطلوبة ({qty}).",
            )
            return _customer_redirect(dist_id, "sales")

        item_total = qty * (price - discount)
        total_amount += item_total
        total_qty += qty
        parsed_items.append(
            {"product": product, "quantity": qty, "price": price, "discount": discount}
        )

    total_amount = total_amount.quantize(Decimal("0.01"))
    balance_before = account.current_balance
    balance_after = balance_before
    if not is_paid:
        balance_after = (balance_before + total_amount).quantize(Decimal("0.01"))

    bill = CustomerSalesBill.objects.create(
        date=bill_date,
        total_amount=total_amount,
        is_paid=is_paid,
        balance_before=balance_before,
        balance_after=balance_after,
        customer=customer,
        distributor=distributor,
    )

    for item in parsed_items:
        CustomerSalesBillItem.objects.create(
            quantity=item["quantity"],
            price_per_item=item["price"],
            discount_per_item=item["discount"],
            product=item["product"],
            bill=bill,
        )
        item["product"].available_quantity -= item["quantity"]
        item["product"].save(update_fields=["available_quantity"])

    account.current_balance = balance_after
    account.current_quantity += total_qty
    account.save(update_fields=["current_balance", "current_quantity"])

    messages.success(request, f"تم حفظ فاتورة المبيعات رقم #{bill.pk} بنجاح.")
    return _customer_redirect(dist_id, "sales")


# =====================================================================
# Payment
# =====================================================================


@require_POST
@transaction.atomic
def customer_save_payment(request, dist_id):
    """Save a customer payment."""
    distributor = get_object_or_404(Distributor, pk=dist_id)
    customer_id = request.POST.get("customer_id")
    wallet_id = request.POST.get("wallet_id")
    amount = request.POST.get("amount", "0")
    pay_date = request.POST.get("date", str(date.today()))

    try:
        amount = Decimal(amount).quantize(Decimal("0.01"))
        if amount <= 0:
            raise ValueError
    except (InvalidOperation, ValueError):
        messages.error(request, "يرجى إدخال مبلغ صحيح أكبر من صفر.")
        return _customer_redirect(dist_id, "payment")

    customer = get_object_or_404(Customer, pk=customer_id)
    account = get_object_or_404(
        CustomerDistributorAccount.objects.select_for_update(),
        customer=customer,
        distributor=distributor,
    )
    wallet = get_object_or_404(
        Wallet.objects.select_for_update(), pk=wallet_id
    )

    balance_before = account.current_balance
    balance_after = (balance_before - amount).quantize(Decimal("0.01"))

    CustomerPay.objects.create(
        date=pay_date,
        amount_paid=amount,
        balance_before=balance_before,
        balance_after=balance_after,
        wallet=wallet,
        customer=customer,
        distributor=distributor,
    )

    account.current_balance = balance_after
    account.last_payment_date = pay_date
    account.save(update_fields=["current_balance", "last_payment_date"])

    wallet.current_balance += amount
    wallet.save(update_fields=["current_balance"])

    messages.success(request, "تم تسجيل الدفعة بنجاح.")
    return _customer_redirect(dist_id, "payment")


# =====================================================================
# Return
# =====================================================================


@require_POST
@transaction.atomic
def customer_save_return(request, dist_id):
    """Save a customer return with items."""
    distributor = get_object_or_404(Distributor, pk=dist_id)
    customer_id = request.POST.get("customer_id")
    return_date = request.POST.get("date", str(date.today()))
    reason = request.POST.get("reason", "").strip()
    items_json = request.POST.get("items", "[]")

    try:
        items = json.loads(items_json)
    except (json.JSONDecodeError, TypeError):
        messages.error(request, "بيانات الأصناف غير صالحة.")
        return _customer_redirect(dist_id, "return")

    if not items:
        messages.error(request, "يرجى إضافة صنف واحد على الأقل.")
        return _customer_redirect(dist_id, "return")

    customer = get_object_or_404(Customer, pk=customer_id)
    account = get_object_or_404(
        CustomerDistributorAccount.objects.select_for_update(),
        customer=customer,
        distributor=distributor,
    )

    total_amount = Decimal("0")
    total_qty = 0
    parsed_items = []

    for item in items:
        try:
            qty = int(item["quantity"])
            price = Decimal(str(item["price"]))
            product_name = item["product_name"].strip()
        except (KeyError, ValueError, InvalidOperation):
            messages.error(request, "بيانات أحد الأصناف غير صالحة.")
            return _customer_redirect(dist_id, "return")

        product = Product.objects.filter(
            name=product_name, distributor=distributor
        ).first()
        if not product:
            messages.error(request, f"المنتج '{product_name}' غير موجود.")
            return _customer_redirect(dist_id, "return")

        # Validate that the customer actually purchased this product before
        was_sold = CustomerSalesBillItem.objects.filter(
            product=product,
            bill__customer=customer,
            bill__distributor=distributor,
        ).exists()
        if not was_sold:
            messages.error(
                request,
                f"العميل '{customer.name}' لم يشتري المنتج '{product_name}' من قبل.",
            )
            return _customer_redirect(dist_id, "return")

        item_total = qty * price
        total_amount += item_total
        total_qty += qty
        parsed_items.append(
            {"product": product, "quantity": qty, "price": price}
        )

    total_amount = total_amount.quantize(Decimal("0.01"))
    balance_before = account.current_balance
    balance_after = (balance_before - total_amount).quantize(Decimal("0.01"))

    ret = CustomerReturn.objects.create(
        date=return_date,
        total_amount=total_amount,
        balance_before=balance_before,
        balance_after=balance_after,
        customer=customer,
        distributor=distributor,
        reason=reason or None,
    )

    for item in parsed_items:
        CustomerReturnItem.objects.create(
            price_at_return=item["price"],
            quantity=item["quantity"],
            customer_return=ret,
            product=item["product"],
        )
        item["product"].available_quantity += item["quantity"]
        item["product"].save(update_fields=["available_quantity"])

    account.current_balance = balance_after
    account.current_quantity -= total_qty
    account.save(update_fields=["current_balance", "current_quantity"])

    messages.success(request, f"تم حفظ المرتجع رقم #{ret.pk} بنجاح.")
    return _customer_redirect(dist_id, "return")


# =====================================================================
# Accounts
# =====================================================================


@require_POST
@transaction.atomic
def customer_account_add(request, dist_id):
    """Add a new customer account."""
    distributor = get_object_or_404(Distributor, pk=dist_id)
    name = request.POST.get("name", "").strip()
    balance = request.POST.get("balance", "0")
    quantity = request.POST.get("quantity", "0")

    if not name:
        messages.error(request, "يرجى إدخال اسم العميل.")
        return _customer_redirect(dist_id, "accounts")

    try:
        balance = Decimal(balance).quantize(Decimal("0.01"))
        quantity = int(quantity)
    except (InvalidOperation, ValueError):
        messages.error(request, "يرجى إدخال بيانات صحيحة.")
        return _customer_redirect(dist_id, "accounts")

    customer, _ = Customer.objects.get_or_create(name=name)

    if CustomerDistributorAccount.objects.filter(
        customer=customer, distributor=distributor
    ).exists():
        messages.error(request, "هذا العميل لديه حساب بالفعل مع هذا الموزع.")
        return _customer_redirect(dist_id, "accounts")

    CustomerDistributorAccount.objects.create(
        customer=customer,
        distributor=distributor,
        current_balance=balance,
        current_quantity=quantity,
    )
    messages.success(request, f"تم إضافة العميل '{name}' بنجاح.")
    return _customer_redirect(dist_id, "accounts")


def customer_account_detail(request, dist_id, pk):
    """Show customer transaction history for a distributor."""
    distributor = get_object_or_404(Distributor, pk=dist_id)
    account = get_object_or_404(
        CustomerDistributorAccount.objects.select_related("customer"),
        pk=pk,
        distributor=distributor,
    )
    customer = account.customer

    sales = CustomerSalesBill.objects.filter(
        customer=customer, distributor=distributor
    ).order_by("-date", "-pk")
    payments = CustomerPay.objects.filter(
        customer=customer, distributor=distributor
    ).order_by("-date", "-pk")
    returns = CustomerReturn.objects.filter(
        customer=customer, distributor=distributor
    ).order_by("-date", "-pk")

    transactions = []
    for s in sales:
        qty = (
            CustomerSalesBillItem.objects.filter(bill=s)
            .aggregate(total=Sum("quantity"))["total"]
            or 0
        )
        transactions.append(
            {
                "type": "فاتورة مبيعات",
                "type_key": "sales",
                "id": s.pk,
                "date": s.date,
                "amount": s.total_amount,
                "balance_before": s.balance_before,
                "balance_after": s.balance_after,
                "quantity": qty,
            }
        )
    for p in payments:
        transactions.append(
            {
                "type": "دفعة",
                "type_key": "payment",
                "id": p.pk,
                "date": p.date,
                "amount": p.amount_paid,
                "balance_before": p.balance_before,
                "balance_after": p.balance_after,
                "quantity": 0,
            }
        )
    for r in returns:
        qty = (
            CustomerReturnItem.objects.filter(customer_return=r)
            .aggregate(total=Sum("quantity"))["total"]
            or 0
        )
        transactions.append(
            {
                "type": "مرتجع",
                "type_key": "return",
                "id": r.pk,
                "date": r.date,
                "amount": r.total_amount,
                "balance_before": r.balance_before,
                "balance_after": r.balance_after,
                "quantity": qty,
            }
        )

    transactions.sort(key=lambda t: (str(t["date"]), t["id"]), reverse=True)

    return render(
        request,
        "core/customer/account_detail.html",
        {
            "distributor": distributor,
            "account": account,
            "customer": customer,
            "transactions": transactions,
        },
    )


@require_POST
@transaction.atomic
def customer_edit_name(request, dist_id, pk):
    """Edit customer name."""
    account = get_object_or_404(CustomerDistributorAccount, pk=pk, distributor_id=dist_id)
    customer = account.customer
    new_name = request.POST.get("name", "").strip()

    if not new_name:
        messages.error(request, "يرجى إدخال اسم العميل.")
        return redirect("core:customer_account_detail", dist_id=dist_id, pk=pk)

    if Customer.objects.filter(name=new_name).exclude(pk=customer.pk).exists():
        messages.error(request, "هذا الاسم مستخدم بالفعل.")
        return redirect("core:customer_account_detail", dist_id=dist_id, pk=pk)

    old_name = customer.name
    customer.name = new_name
    customer.save(update_fields=["name"])
    log_edits("Customer", customer.pk, [("name", old_name, new_name)])
    messages.success(request, "تم تعديل اسم العميل بنجاح.")
    return redirect("core:customer_account_detail", dist_id=dist_id, pk=pk)


# =====================================================================
# Transaction Detail / Edit / Delete
# =====================================================================


def customer_transaction_detail(request, txn_type, pk):
    """View a single customer transaction with its items."""
    if txn_type == "sales":
        txn = get_object_or_404(CustomerSalesBill, pk=pk)
        items = CustomerSalesBillItem.objects.filter(bill=txn).select_related("product")
    elif txn_type == "payment":
        txn = get_object_or_404(CustomerPay, pk=pk)
        items = []
    elif txn_type == "return":
        txn = get_object_or_404(CustomerReturn, pk=pk)
        items = CustomerReturnItem.objects.filter(customer_return=txn).select_related(
            "product"
        )
    else:
        messages.error(request, "نوع العملية غير صالح.")
        return redirect("core:dashboard")

    return render(
        request,
        "core/customer/transaction_detail.html",
        {"txn": txn, "items": items, "txn_type": txn_type},
    )


@require_POST
@transaction.atomic
def customer_transaction_edit(request, txn_type, pk):
    """Edit a customer transaction."""
    if txn_type == "sales":
        return _edit_sales(request, pk)
    elif txn_type == "payment":
        return _edit_customer_payment(request, pk)
    elif txn_type == "return":
        return _edit_customer_return(request, pk)
    messages.error(request, "نوع العملية غير صالح.")
    return redirect("core:dashboard")


@require_POST
@transaction.atomic
def customer_transaction_delete(request, txn_type, pk):
    """Delete a customer transaction and cascade balances."""
    if txn_type == "sales":
        bill = get_object_or_404(CustomerSalesBill, pk=pk)
        cust_id, dist_id = bill.customer_id, bill.distributor_id
        bill.delete()
    elif txn_type == "payment":
        pay = get_object_or_404(CustomerPay, pk=pk)
        cust_id, dist_id = pay.customer_id, pay.distributor_id
        wallet = Wallet.objects.select_for_update().get(pk=pay.wallet_id)
        wallet.current_balance -= pay.amount_paid
        wallet.save(update_fields=["current_balance"])
        pay.delete()
    elif txn_type == "return":
        ret = get_object_or_404(CustomerReturn, pk=pk)
        cust_id, dist_id = ret.customer_id, ret.distributor_id
        ret.delete()
    else:
        messages.error(request, "نوع العملية غير صالح.")
        return redirect("core:dashboard")

    cascade_customer_balances(cust_id, dist_id)

    # Recalculate WAC for affected products
    affected_products = set()
    if txn_type == "sales":
        for item in CustomerSalesBillItem.objects.filter(bill_id=pk):
            affected_products.add(item.product_id)
    elif txn_type == "return":
        for item in CustomerReturnItem.objects.filter(customer_return_id=pk):
            affected_products.add(item.product_id)
    for pid in affected_products:
        recalculate_product_wac_and_quantity(pid)

    account = CustomerDistributorAccount.objects.filter(
        customer_id=cust_id, distributor_id=dist_id
    ).first()
    if account:
        messages.success(request, "تم حذف العملية بنجاح.")
        return redirect(
            "core:customer_account_detail", dist_id=dist_id, pk=account.pk
        )
    messages.success(request, "تم حذف العملية بنجاح.")
    return _customer_redirect(dist_id, "accounts")


# ------------------------------------------------------------------
# Edit helpers
# ------------------------------------------------------------------


def _edit_sales(request, pk):
    """Edit a customer sales bill."""
    bill = get_object_or_404(CustomerSalesBill, pk=pk)
    cust_id, dist_id = bill.customer_id, bill.distributor_id
    items_json = request.POST.get("items", "[]")
    new_date = request.POST.get("date", str(bill.date))
    new_is_paid = request.POST.get("is_paid") == "1"

    try:
        new_items = json.loads(items_json)
    except (json.JSONDecodeError, TypeError):
        messages.error(request, "بيانات الأصناف غير صالحة.")
        return redirect("core:customer_transaction_detail", txn_type="sales", pk=pk)

    changes = []
    if str(bill.date) != new_date:
        changes.append(("date", str(bill.date), new_date))
    if bill.is_paid != new_is_paid:
        changes.append(("is_paid", bill.is_paid, new_is_paid))

    old_items = list(
        CustomerSalesBillItem.objects.filter(bill=bill).values_list(
            "product__name", "quantity", "price_per_item", "discount_per_item"
        )
    )
    CustomerSalesBillItem.objects.filter(bill=bill).delete()

    total_amount = Decimal("0")
    distributor = Distributor.objects.get(pk=dist_id)

    for item in new_items:
        qty = int(item["quantity"])
        price = Decimal(str(item["price"]))
        discount = Decimal(str(item.get("discount", "0")))
        product_name = item["product_name"].strip()

        product = Product.objects.filter(
            name=product_name, distributor=distributor
        ).first()
        if not product:
            messages.error(request, f"المنتج '{product_name}' غير موجود.")
            return redirect("core:customer_transaction_detail", txn_type="sales", pk=pk)

        CustomerSalesBillItem.objects.create(
            quantity=qty,
            price_per_item=price,
            discount_per_item=discount,
            product=product,
            bill=bill,
        )
        total_amount += qty * (price - discount)

    total_amount = total_amount.quantize(Decimal("0.01"))
    if bill.total_amount != total_amount:
        changes.append(("total_amount", bill.total_amount, total_amount))

    bill.date = new_date
    bill.is_paid = new_is_paid
    bill.total_amount = total_amount
    bill.save(update_fields=["date", "is_paid", "total_amount"])

    if changes:
        log_edits("Customer_Sales_Bills", pk, changes)

    cascade_customer_balances(cust_id, dist_id)

    affected = set()
    for name, *_ in old_items:
        p = Product.objects.filter(name=name, distributor=distributor).first()
        if p:
            affected.add(p.pk)
    for item in new_items:
        p = Product.objects.filter(
            name=item["product_name"].strip(), distributor=distributor
        ).first()
        if p:
            affected.add(p.pk)
    for pid in affected:
        recalculate_product_wac_and_quantity(pid)

    messages.success(request, "تم تعديل فاتورة المبيعات بنجاح.")
    account = CustomerDistributorAccount.objects.filter(
        customer_id=cust_id, distributor_id=dist_id
    ).first()
    if account:
        return redirect("core:customer_account_detail", dist_id=dist_id, pk=account.pk)
    return _customer_redirect(dist_id, "accounts")


def _edit_customer_payment(request, pk):
    """Edit a customer payment."""
    pay = get_object_or_404(CustomerPay, pk=pk)
    cust_id, dist_id = pay.customer_id, pay.distributor_id

    new_amount = request.POST.get("amount", str(pay.amount_paid))
    new_date = request.POST.get("date", str(pay.date))

    try:
        new_amount = Decimal(new_amount).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        messages.error(request, "يرجى إدخال مبلغ صحيح.")
        return redirect("core:customer_transaction_detail", txn_type="payment", pk=pk)

    changes = []
    if pay.amount_paid != new_amount:
        changes.append(("amount_paid", pay.amount_paid, new_amount))
        diff = new_amount - pay.amount_paid
        wallet = Wallet.objects.select_for_update().get(pk=pay.wallet_id)
        wallet.current_balance += diff
        wallet.save(update_fields=["current_balance"])

    if str(pay.date) != new_date:
        changes.append(("date", str(pay.date), new_date))

    pay.amount_paid = new_amount
    pay.date = new_date
    pay.save(update_fields=["amount_paid", "date"])

    if changes:
        log_edits("Customer_Pays", pk, changes)

    cascade_customer_balances(cust_id, dist_id)

    messages.success(request, "تم تعديل الدفعة بنجاح.")
    account = CustomerDistributorAccount.objects.filter(
        customer_id=cust_id, distributor_id=dist_id
    ).first()
    if account:
        return redirect("core:customer_account_detail", dist_id=dist_id, pk=account.pk)
    return _customer_redirect(dist_id, "accounts")


def _edit_customer_return(request, pk):
    """Edit a customer return."""
    ret = get_object_or_404(CustomerReturn, pk=pk)
    cust_id, dist_id = ret.customer_id, ret.distributor_id
    items_json = request.POST.get("items", "[]")
    new_date = request.POST.get("date", str(ret.date))
    new_reason = request.POST.get("reason", "").strip()

    try:
        new_items = json.loads(items_json)
    except (json.JSONDecodeError, TypeError):
        messages.error(request, "بيانات الأصناف غير صالحة.")
        return redirect("core:customer_transaction_detail", txn_type="return", pk=pk)

    changes = []
    if str(ret.date) != new_date:
        changes.append(("date", str(ret.date), new_date))
    if (ret.reason or "") != new_reason:
        changes.append(("reason", ret.reason or "", new_reason))

    old_items = list(
        CustomerReturnItem.objects.filter(customer_return=ret).values_list(
            "product__name", "quantity", "price_at_return"
        )
    )
    CustomerReturnItem.objects.filter(customer_return=ret).delete()

    distributor = Distributor.objects.get(pk=dist_id)
    total_amount = Decimal("0")

    for item in new_items:
        qty = int(item["quantity"])
        price = Decimal(str(item["price"]))
        product_name = item["product_name"].strip()
        product = get_object_or_404(
            Product, name=product_name, distributor=distributor
        )

        CustomerReturnItem.objects.create(
            price_at_return=price,
            quantity=qty,
            customer_return=ret,
            product=product,
        )
        total_amount += qty * price

    total_amount = total_amount.quantize(Decimal("0.01"))
    if ret.total_amount != total_amount:
        changes.append(("total_amount", ret.total_amount, total_amount))

    ret.date = new_date
    ret.reason = new_reason or None
    ret.total_amount = total_amount
    ret.save(update_fields=["date", "reason", "total_amount"])

    if changes:
        log_edits("Customer_Returns", pk, changes)

    cascade_customer_balances(cust_id, dist_id)

    affected = set()
    for name, *_ in old_items:
        p = Product.objects.filter(name=name, distributor=distributor).first()
        if p:
            affected.add(p.pk)
    for item in new_items:
        p = Product.objects.filter(
            name=item["product_name"].strip(), distributor=distributor
        ).first()
        if p:
            affected.add(p.pk)
    for pid in affected:
        recalculate_product_wac_and_quantity(pid)

    messages.success(request, "تم تعديل المرتجع بنجاح.")
    account = CustomerDistributorAccount.objects.filter(
        customer_id=cust_id, distributor_id=dist_id
    ).first()
    if account:
        return redirect("core:customer_account_detail", dist_id=dist_id, pk=account.pk)
    return _customer_redirect(dist_id, "accounts")


# =====================================================================
# API endpoints
# =====================================================================


def api_customer_balance(request, cust_id, dist_id):
    """Return current customer-distributor account balance as JSON."""
    account = get_object_or_404(
        CustomerDistributorAccount, customer_id=cust_id, distributor_id=dist_id
    )
    return JsonResponse(
        {
            "customer_id": cust_id,
            "distributor_id": dist_id,
            "current_balance": float(account.current_balance),
            "current_quantity": account.current_quantity,
        }
    )
