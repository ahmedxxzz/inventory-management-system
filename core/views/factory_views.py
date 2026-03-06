"""Factory module views: purchase, payment, return, accounts."""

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
    Distributor,
    Factory,
    FactoryPay,
    FactoryPurchaseBill,
    FactoryPurchaseBillItem,
    FactoryReturn,
    FactoryReturnItem,
    Product,
    Wallet,
)
from core.services.balance_cascade import cascade_factory_balances
from core.services.edit_logger import log_edits
from core.services.wac_recalculator import recalculate_product_wac_and_quantity

logger = logging.getLogger(__name__)

FACTORY_TABS = ["purchase", "payment", "return", "accounts"]


def _factory_redirect(tab="purchase"):
    """Redirect to the factory module preserving the active tab."""
    return redirect(f"{reverse('core:factory_module')}?tab={tab}")


# =====================================================================
# Module entry point  (GET only — all POSTs go to dedicated URLs)
# =====================================================================


def factory_module(request):
    """Single-page factory module with tab switching via ?tab=."""
    tab = request.GET.get("tab", "purchase")
    if tab not in FACTORY_TABS:
        tab = "purchase"

    # Password gate for accounts tab
    if tab == "accounts":
        _tab_key = "factory_accounts"
        if not (request.session.get("ims_unlocked") or request.session.get("ims_protected_tab") == _tab_key):
            request.session["ims_next"] = request.get_full_path()
            return redirect("core:password_gate")
        request.session.pop("ims_unlocked", None)
        request.session["ims_protected_tab"] = _tab_key
    else:
        request.session.pop("ims_protected_tab", None)

    ctx = {"active_tab": tab, "tabs": FACTORY_TABS}

    if tab == "purchase":
        ctx["factories"] = Factory.objects.order_by("name")
        ctx["distributors"] = Distributor.objects.order_by("name")
    elif tab == "payment":
        ctx["factories"] = Factory.objects.order_by("name")
        ctx["wallets"] = Wallet.objects.order_by("name")
    elif tab == "return":
        ctx["factories"] = Factory.objects.order_by("name")
    elif tab == "accounts":
        q = request.GET.get("q", "").strip()
        factories = Factory.objects.order_by("name")
        if q:
            factories = factories.filter(name__icontains=q)
        ctx["factories"] = factories
        ctx["q"] = q

    return render(request, "core/factory/module.html", ctx)


@require_POST
@transaction.atomic
def factory_save_purchase(request):
    """Save a factory purchase bill with all its items."""
    factory_id = request.POST.get("factory_id")
    bill_date = request.POST.get("date", str(date.today()))
    is_paid = request.POST.get("is_paid") == "1"
    items_json = request.POST.get("items", "[]")

    try:
        items = json.loads(items_json)
    except (json.JSONDecodeError, TypeError):
        messages.error(request, "بيانات الأصناف غير صالحة.")
        return _factory_redirect("purchase")

    if not items:
        messages.error(request, "يرجى إضافة صنف واحد على الأقل.")
        return _factory_redirect("purchase")

    factory = get_object_or_404(
        Factory.objects.select_for_update(), pk=factory_id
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
            distributor_name = item.get("distributor_name", "").strip()
        except (KeyError, ValueError, InvalidOperation):
            messages.error(request, "بيانات أحد الأصناف غير صالحة.")
            return _factory_redirect("purchase")

        item_total = qty * (price - discount)
        total_amount += item_total
        total_qty += qty
        parsed_items.append(
            {
                "product_name": product_name,
                "distributor_name": distributor_name,
                "quantity": qty,
                "price": price,
                "discount": discount,
            }
        )

    total_amount = total_amount.quantize(Decimal("0.01"))
    balance_before = factory.current_balance
    balance_after = balance_before
    if not is_paid:
        balance_after = (balance_before + total_amount).quantize(Decimal("0.01"))

    bill = FactoryPurchaseBill.objects.create(
        date=bill_date,
        total_amount=total_amount,
        is_paid=is_paid,
        balance_before=balance_before,
        balance_after=balance_after,
        factory=factory,
    )

    for item in parsed_items:
        product = Product.objects.filter(name=item["product_name"]).first()
        if not product:
            dist = get_object_or_404(Distributor, name=item["distributor_name"])
            product = Product.objects.create(
                name=item["product_name"], distributor=dist
            )

        old_qty = product.available_quantity
        old_wac = float(product.weighted_average_cost)
        new_qty = item["quantity"]
        net_price = float(item["price"] - item["discount"])

        if (old_qty + new_qty) > 0:
            new_wac = round(
                ((old_qty * old_wac) + (new_qty * net_price)) / (old_qty + new_qty), 2
            )
        else:
            new_wac = round(net_price, 2)

        product.available_quantity += new_qty
        product.weighted_average_cost = new_wac
        product.save(update_fields=["available_quantity", "weighted_average_cost"])

        FactoryPurchaseBillItem.objects.create(
            quantity=new_qty,
            price_per_item=item["price"],
            discount_per_item=item["discount"],
            bill=bill,
            product=product,
        )

    factory.current_balance = balance_after
    factory.current_quantity += total_qty
    factory.last_purchase_date = bill_date
    factory.save(
        update_fields=["current_balance", "current_quantity", "last_purchase_date"]
    )

    messages.success(request, f"تم حفظ فاتورة الشراء رقم #{bill.pk} بنجاح.")
    return _factory_redirect("purchase")


# =====================================================================
# Payment
# =====================================================================


@require_POST
@transaction.atomic
def factory_save_payment(request):
    """Save a factory payment."""
    factory_id = request.POST.get("factory_id")
    wallet_id = request.POST.get("wallet_id")
    amount = request.POST.get("amount", "0")
    pay_date = request.POST.get("date", str(date.today()))

    try:
        amount = Decimal(amount).quantize(Decimal("0.01"))
        if amount <= 0:
            raise ValueError
    except (InvalidOperation, ValueError):
        messages.error(request, "يرجى إدخال مبلغ صحيح أكبر من صفر.")
        return _factory_redirect("payment")

    factory = get_object_or_404(
        Factory.objects.select_for_update(), pk=factory_id
    )
    wallet = get_object_or_404(
        Wallet.objects.select_for_update(), pk=wallet_id
    )

    if wallet.current_balance < amount:
        messages.error(request, "رصيد الخزنة غير كافٍ لإتمام العملية.")
        return _factory_redirect("payment")

    balance_before = factory.current_balance
    balance_after = (balance_before - amount).quantize(Decimal("0.01"))

    FactoryPay.objects.create(
        amount_paid=amount,
        date=pay_date,
        balance_before=balance_before,
        balance_after=balance_after,
        factory=factory,
        wallet=wallet,
    )

    factory.current_balance = balance_after
    factory.save(update_fields=["current_balance"])

    wallet.current_balance -= amount
    wallet.save(update_fields=["current_balance"])

    messages.success(request, "تم تسجيل الدفعة بنجاح.")
    return _factory_redirect("payment")


# =====================================================================
# Return
# =====================================================================


@require_POST
@transaction.atomic
def factory_save_return(request):
    """Save a factory return with items."""
    factory_id = request.POST.get("factory_id")
    return_date = request.POST.get("date", str(date.today()))
    reason = request.POST.get("reason", "").strip()
    items_json = request.POST.get("items", "[]")

    try:
        items = json.loads(items_json)
    except (json.JSONDecodeError, TypeError):
        messages.error(request, "بيانات الأصناف غير صالحة.")
        return _factory_redirect("return")

    if not items:
        messages.error(request, "يرجى إضافة صنف واحد على الأقل.")
        return _factory_redirect("return")

    factory = get_object_or_404(
        Factory.objects.select_for_update(), pk=factory_id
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
            return _factory_redirect("return")

        product = Product.objects.filter(name=product_name).first()
        if not product:
            messages.error(request, f"المنتج '{product_name}' غير موجود.")
            return _factory_redirect("return")

        if product.available_quantity < qty:
            messages.error(
                request,
                f"الكمية المتاحة من '{product_name}' ({product.available_quantity}) "
                f"أقل من الكمية المطلوبة ({qty}).",
            )
            return _factory_redirect("return")

        item_total = qty * price
        total_amount += item_total
        total_qty += qty
        parsed_items.append(
            {"product": product, "quantity": qty, "price": price}
        )

    total_amount = total_amount.quantize(Decimal("0.01"))
    balance_before = factory.current_balance
    balance_after = (balance_before - total_amount).quantize(Decimal("0.01"))

    ret = FactoryReturn.objects.create(
        date=return_date,
        total_amount=total_amount,
        balance_before=balance_before,
        balance_after=balance_after,
        factory=factory,
        reason=reason or None,
    )

    for item in parsed_items:
        FactoryReturnItem.objects.create(
            quantity=item["quantity"],
            price_at_return=item["price"],
            factory_return=ret,
            product=item["product"],
        )
        item["product"].available_quantity -= item["quantity"]
        item["product"].save(update_fields=["available_quantity"])

    factory.current_balance = balance_after
    factory.current_quantity -= total_qty
    factory.save(update_fields=["current_balance", "current_quantity"])

    messages.success(request, f"تم حفظ المرتجع رقم #{ret.pk} بنجاح.")
    return _factory_redirect("return")


# =====================================================================
# Accounts
# =====================================================================


@require_POST
@transaction.atomic
def factory_account_add(request):
    """Add a new factory account."""
    name = request.POST.get("name", "").strip()
    balance = request.POST.get("balance", "0")
    quantity = request.POST.get("quantity", "0")

    if not name:
        messages.error(request, "يرجى إدخال اسم المصنع.")
        return _factory_redirect("accounts")

    if Factory.objects.filter(name=name).exists():
        messages.error(request, "هذا المصنع موجود بالفعل.")
        return _factory_redirect("accounts")

    try:
        balance = Decimal(balance).quantize(Decimal("0.01"))
        quantity = int(quantity)
    except (InvalidOperation, ValueError):
        messages.error(request, "يرجى إدخال بيانات صحيحة.")
        return _factory_redirect("accounts")

    Factory.objects.create(
        name=name, current_balance=balance, current_quantity=quantity
    )
    messages.success(request, f"تم إضافة المصنع '{name}' بنجاح.")
    return _factory_redirect("accounts")


def factory_account_detail(request, pk):
    """Show factory transaction history."""
    factory = get_object_or_404(Factory, pk=pk)

    purchases = FactoryPurchaseBill.objects.filter(factory=factory).order_by(
        "-date", "-pk"
    )
    payments = FactoryPay.objects.filter(factory=factory).order_by("-date", "-pk")
    returns = FactoryReturn.objects.filter(factory=factory).order_by("-date", "-pk")

    transactions = []
    for p in purchases:
        qty = (
            FactoryPurchaseBillItem.objects.filter(bill=p)
            .aggregate(total=Sum("quantity"))["total"]
            or 0
        )
        transactions.append(
            {
                "type": "فاتورة شراء",
                "type_key": "purchase",
                "id": p.pk,
                "date": p.date,
                "amount": p.total_amount,
                "balance_before": p.balance_before,
                "balance_after": p.balance_after,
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
            FactoryReturnItem.objects.filter(factory_return=r)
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
        "core/factory/account_detail.html",
        {"factory": factory, "transactions": transactions},
    )


@require_POST
@transaction.atomic
def factory_edit_name(request, pk):
    """Edit factory name."""
    factory = get_object_or_404(Factory, pk=pk)
    new_name = request.POST.get("name", "").strip()
    if not new_name:
        messages.error(request, "يرجى إدخال اسم المصنع.")
        return redirect("core:factory_account_detail", pk=pk)

    if Factory.objects.filter(name=new_name).exclude(pk=pk).exists():
        messages.error(request, "هذا الاسم مستخدم بالفعل.")
        return redirect("core:factory_account_detail", pk=pk)

    old_name = factory.name
    factory.name = new_name
    factory.save(update_fields=["name"])
    log_edits("Factories", pk, [("name", old_name, new_name)])
    messages.success(request, "تم تعديل اسم المصنع بنجاح.")
    return redirect("core:factory_account_detail", pk=pk)


# =====================================================================
# Transaction Detail / Edit / Delete
# =====================================================================


def factory_transaction_detail(request, txn_type, pk):
    """View a single factory transaction with its items."""
    if txn_type == "purchase":
        txn = get_object_or_404(FactoryPurchaseBill, pk=pk)
        items = FactoryPurchaseBillItem.objects.filter(bill=txn).select_related(
            "product"
        )
        template = "core/factory/transaction_detail.html"
    elif txn_type == "payment":
        txn = get_object_or_404(FactoryPay, pk=pk)
        items = []
        template = "core/factory/transaction_detail.html"
    elif txn_type == "return":
        txn = get_object_or_404(FactoryReturn, pk=pk)
        items = FactoryReturnItem.objects.filter(factory_return=txn).select_related(
            "product"
        )
        template = "core/factory/transaction_detail.html"
    else:
        messages.error(request, "نوع العملية غير صالح.")
        return _factory_redirect()

    return render(
        request,
        template,
        {"txn": txn, "items": items, "txn_type": txn_type},
    )


@require_POST
@transaction.atomic
def factory_transaction_edit(request, txn_type, pk):
    """Edit a factory transaction."""
    if txn_type == "purchase":
        return _edit_purchase(request, pk)
    elif txn_type == "payment":
        return _edit_payment(request, pk)
    elif txn_type == "return":
        return _edit_return(request, pk)
    messages.error(request, "نوع العملية غير صالح.")
    return _factory_redirect()


@require_POST
@transaction.atomic
def factory_transaction_delete(request, txn_type, pk):
    """Delete a factory transaction and cascade balances."""
    if txn_type == "purchase":
        bill = get_object_or_404(FactoryPurchaseBill, pk=pk)
        factory_id = bill.factory_id
        bill.delete()
    elif txn_type == "payment":
        pay = get_object_or_404(FactoryPay, pk=pk)
        factory_id = pay.factory_id
        wallet = Wallet.objects.select_for_update().get(pk=pay.wallet_id)
        wallet.current_balance += pay.amount_paid
        wallet.save(update_fields=["current_balance"])
        pay.delete()
    elif txn_type == "return":
        ret = get_object_or_404(FactoryReturn, pk=pk)
        factory_id = ret.factory_id
        ret.delete()
    else:
        messages.error(request, "نوع العملية غير صالح.")
        return _factory_redirect()

    cascade_factory_balances(factory_id)

    # Recalculate WAC for all affected products
    affected_products = set()
    if txn_type == "purchase":
        for item in FactoryPurchaseBillItem.objects.filter(bill_id=pk):
            affected_products.add(item.product_id)
    elif txn_type == "return":
        for item in FactoryReturnItem.objects.filter(factory_return_id=pk):
            affected_products.add(item.product_id)
    for pid in affected_products:
        recalculate_product_wac_and_quantity(pid)

    messages.success(request, "تم حذف العملية بنجاح.")
    return redirect("core:factory_account_detail", pk=factory_id)


# ------------------------------------------------------------------
# Edit helpers
# ------------------------------------------------------------------


def _edit_purchase(request, pk):
    """Edit a factory purchase bill."""
    bill = get_object_or_404(FactoryPurchaseBill, pk=pk)
    factory_id = bill.factory_id
    items_json = request.POST.get("items", "[]")
    new_date = request.POST.get("date", str(bill.date))
    new_is_paid = request.POST.get("is_paid") == "1"

    try:
        new_items = json.loads(items_json)
    except (json.JSONDecodeError, TypeError):
        messages.error(request, "بيانات الأصناف غير صالحة.")
        return redirect("core:factory_transaction_detail", txn_type="purchase", pk=pk)

    changes = []
    if str(bill.date) != new_date:
        changes.append(("date", str(bill.date), new_date))
    if bill.is_paid != new_is_paid:
        changes.append(("is_paid", bill.is_paid, new_is_paid))

    # Delete old items, create new ones
    old_items = list(
        FactoryPurchaseBillItem.objects.filter(bill=bill).values_list(
            "product__name", "quantity", "price_per_item", "discount_per_item"
        )
    )
    FactoryPurchaseBillItem.objects.filter(bill=bill).delete()

    total_amount = Decimal("0")
    for item in new_items:
        qty = int(item["quantity"])
        price = Decimal(str(item["price"]))
        discount = Decimal(str(item.get("discount", "0")))
        product_name = item["product_name"].strip()

        product = Product.objects.filter(name=product_name).first()
        if not product:
            dist_name = item.get("distributor_name", "").strip()
            dist = get_object_or_404(Distributor, name=dist_name)
            product = Product.objects.create(name=product_name, distributor=dist)

        FactoryPurchaseBillItem.objects.create(
            quantity=qty,
            price_per_item=price,
            discount_per_item=discount,
            bill=bill,
            product=product,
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
        log_edits("Factory_Purchases_Bills", pk, changes)

    cascade_factory_balances(factory_id)

    # Recalculate WAC for all affected products
    affected = set()
    for name, *_ in old_items:
        p = Product.objects.filter(name=name).first()
        if p:
            affected.add(p.pk)
    for item in new_items:
        p = Product.objects.filter(name=item["product_name"].strip()).first()
        if p:
            affected.add(p.pk)
    for pid in affected:
        recalculate_product_wac_and_quantity(pid)

    messages.success(request, "تم تعديل فاتورة الشراء بنجاح.")
    return redirect("core:factory_account_detail", pk=factory_id)


def _edit_payment(request, pk):
    """Edit a factory payment."""
    pay = get_object_or_404(FactoryPay, pk=pk)
    factory_id = pay.factory_id

    new_amount = request.POST.get("amount", str(pay.amount_paid))
    new_date = request.POST.get("date", str(pay.date))

    try:
        new_amount = Decimal(new_amount).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        messages.error(request, "يرجى إدخال مبلغ صحيح.")
        return redirect("core:factory_transaction_detail", txn_type="payment", pk=pk)

    changes = []
    if pay.amount_paid != new_amount:
        changes.append(("amount_paid", pay.amount_paid, new_amount))
        # Adjust wallet balance
        diff = new_amount - pay.amount_paid
        wallet = Wallet.objects.select_for_update().get(pk=pay.wallet_id)
        wallet.current_balance -= diff
        wallet.save(update_fields=["current_balance"])

    if str(pay.date) != new_date:
        changes.append(("date", str(pay.date), new_date))

    pay.amount_paid = new_amount
    pay.date = new_date
    pay.save(update_fields=["amount_paid", "date"])

    if changes:
        log_edits("Factory_Pays", pk, changes)

    cascade_factory_balances(factory_id)

    messages.success(request, "تم تعديل الدفعة بنجاح.")
    return redirect("core:factory_account_detail", pk=factory_id)


def _edit_return(request, pk):
    """Edit a factory return."""
    ret = get_object_or_404(FactoryReturn, pk=pk)
    factory_id = ret.factory_id
    items_json = request.POST.get("items", "[]")
    new_date = request.POST.get("date", str(ret.date))
    new_reason = request.POST.get("reason", "").strip()

    try:
        new_items = json.loads(items_json)
    except (json.JSONDecodeError, TypeError):
        messages.error(request, "بيانات الأصناف غير صالحة.")
        return redirect("core:factory_transaction_detail", txn_type="return", pk=pk)

    changes = []
    if str(ret.date) != new_date:
        changes.append(("date", str(ret.date), new_date))
    if (ret.reason or "") != new_reason:
        changes.append(("reason", ret.reason or "", new_reason))

    old_items = list(
        FactoryReturnItem.objects.filter(factory_return=ret).values_list(
            "product__name", "quantity", "price_at_return"
        )
    )
    FactoryReturnItem.objects.filter(factory_return=ret).delete()

    total_amount = Decimal("0")
    for item in new_items:
        qty = int(item["quantity"])
        price = Decimal(str(item["price"]))
        product_name = item["product_name"].strip()
        product = get_object_or_404(Product, name=product_name)

        FactoryReturnItem.objects.create(
            quantity=qty,
            price_at_return=price,
            factory_return=ret,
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
        log_edits("Factory_Returns", pk, changes)

    cascade_factory_balances(factory_id)

    affected = set()
    for name, *_ in old_items:
        p = Product.objects.filter(name=name).first()
        if p:
            affected.add(p.pk)
    for item in new_items:
        p = Product.objects.filter(name=item["product_name"].strip()).first()
        if p:
            affected.add(p.pk)
    for pid in affected:
        recalculate_product_wac_and_quantity(pid)

    messages.success(request, "تم تعديل المرتجع بنجاح.")
    return redirect("core:factory_account_detail", pk=factory_id)


# =====================================================================
# API endpoints
# =====================================================================


def api_factory_balance(request, pk):
    """Return current factory balance as JSON."""
    factory = get_object_or_404(Factory, pk=pk)
    return JsonResponse(
        {
            "id": factory.pk,
            "name": factory.name,
            "current_balance": float(factory.current_balance),
            "current_quantity": factory.current_quantity,
        }
    )


def api_product_search(request):
    """Search for products by name, optionally filter by distributor."""
    q = request.GET.get("q", "").strip()
    distributor_id = request.GET.get("distributor_id")
    factory_name = request.GET.get("factory_name", "").strip()

    if not q:
        return JsonResponse([], safe=False)

    qs = Product.objects.filter(name__icontains=q).select_related("distributor")
    if distributor_id:
        qs = qs.filter(distributor_id=distributor_id)

    results = []
    for p in qs[:20]:
        last_price = None
        if factory_name:
            item = (
                FactoryPurchaseBillItem.objects.filter(
                    product=p, bill__factory__name=factory_name
                )
                .order_by("-bill__date", "-bill__pk")
                .first()
            )
            if item:
                last_price = float(item.price_per_item - item.discount_per_item)

        results.append(
            {
                "id": p.pk,
                "name": p.name,
                "distributor_name": p.distributor.name,
                "available_quantity": p.available_quantity,
                "selling_price": float(p.selling_price),
                "weighted_average_cost": float(p.weighted_average_cost),
                "last_price": last_price,
            }
        )

    return JsonResponse(results, safe=False)
