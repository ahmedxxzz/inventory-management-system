"""Extra costs views."""

from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from core.models import Cost, Wallet


def cost_list(request):
    """List all costs + form to add new one."""
    costs = Cost.objects.select_related("wallet").order_by("-date", "-pk")
    wallets = Wallet.objects.order_by("name")
    return render(
        request, "core/cost_list.html", {"costs": costs, "wallets": wallets}
    )


@require_POST
@transaction.atomic
def cost_add(request):
    """Save a new cost entry."""
    description = request.POST.get("description", "").strip()
    amount = request.POST.get("amount", "0")
    wallet_id = request.POST.get("wallet_id", "")

    if not description:
        messages.error(request, "يرجى إدخال وصف المصروف.")
        return redirect("core:cost_list")

    try:
        amount = Decimal(amount).quantize(Decimal("0.01"))
        if amount <= 0:
            raise ValueError
    except (ValueError, TypeError, InvalidOperation):
        messages.error(request, "يرجى إدخال مبلغ صحيح أكبر من صفر.")
        return redirect("core:cost_list")

    try:
        wallet = Wallet.objects.select_for_update().get(pk=wallet_id)
    except Wallet.DoesNotExist:
        messages.error(request, "يرجى اختيار خزنة صالحة.")
        return redirect("core:cost_list")

    if wallet.current_balance < amount:
        messages.error(request, "رصيد الخزنة غير كافٍ لإتمام العملية.")
        return redirect("core:cost_list")

    wallet.current_balance -= amount
    wallet.save(update_fields=["current_balance"])

    Cost.objects.create(
        amount=amount,
        date=date.today(),
        description=description,
        wallet=wallet,
    )
    messages.success(request, "تم تسجيل المصروف بنجاح.")
    return redirect("core:cost_list")
