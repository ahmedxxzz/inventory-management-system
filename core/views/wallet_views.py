"""Wallet CRUD views."""

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.models import Wallet


def wallet_list(request):
    """List all wallets."""
    wallets = Wallet.objects.order_by("name")
    return render(request, "core/wallet_list.html", {"wallets": wallets})


@require_POST
def wallet_add(request):
    """Create a new wallet."""
    name = request.POST.get("name", "").strip()
    balance = request.POST.get("balance", "0")
    if not name:
        messages.error(request, "يرجى إدخال اسم الخزنة.")
        return redirect("core:wallet_list")

    if Wallet.objects.filter(name=name).exists():
        messages.error(request, "هذه الخزنة موجودة بالفعل.")
        return redirect("core:wallet_list")

    try:
        balance = round(float(balance), 2)
    except (ValueError, TypeError):
        messages.error(request, "يرجى إدخال رصيد صحيح.")
        return redirect("core:wallet_list")

    Wallet.objects.create(name=name, current_balance=balance)
    messages.success(request, f"تم إضافة الخزنة '{name}' بنجاح.")
    return redirect("core:wallet_list")


@require_POST
def wallet_edit(request, pk):
    """Update wallet name and/or balance."""
    wallet = get_object_or_404(Wallet, pk=pk)
    name = request.POST.get("name", "").strip()
    balance = request.POST.get("balance", "0")

    if not name:
        messages.error(request, "يرجى إدخال اسم الخزنة.")
        return redirect("core:wallet_list")

    if Wallet.objects.filter(name=name).exclude(pk=pk).exists():
        messages.error(request, "هذا الاسم مستخدم بالفعل لخزنة أخرى.")
        return redirect("core:wallet_list")

    try:
        balance = round(float(balance), 2)
    except (ValueError, TypeError):
        messages.error(request, "يرجى إدخال رصيد صحيح.")
        return redirect("core:wallet_list")

    wallet.name = name
    wallet.current_balance = balance
    wallet.save()
    messages.success(request, "تم تعديل الخزنة بنجاح.")
    return redirect("core:wallet_list")


@require_POST
def wallet_delete(request, pk):
    """Delete a wallet."""
    wallet = get_object_or_404(Wallet, pk=pk)
    name = wallet.name
    wallet.delete()
    messages.success(request, f"تم حذف الخزنة '{name}' بنجاح.")
    return redirect("core:wallet_list")


def api_wallet_list(request):
    """JSON list of wallets for AJAX dropdowns."""
    data = list(
        Wallet.objects.order_by("name").values("id", "name", "current_balance")
    )
    return JsonResponse(data, safe=False)
