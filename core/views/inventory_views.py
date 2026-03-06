"""Inventory views: dashboard analytics and product details."""

import datetime
from decimal import Decimal

from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render

from core.models import (
    Cost,
    CustomerDistributorAccount,
    CustomerSalesBill,
    CustomerSalesBillItem,
    Distributor,
    Factory,
    FactoryPurchaseBill,
    Product,
    Wallet,
)


# =====================================================================
# Module entry point
# =====================================================================


def inventory_module(request):
    """Single-page inventory module with dynamic tabs.

    ?tab=all          → all products
    ?tab=<dist_id>    → products for that distributor
    ?tab=dashboard    → analytics (password-protected)
    """
    tab = request.GET.get("tab", "all")
    distributors = Distributor.objects.order_by("name")

    # Password gate for dashboard tab
    if tab == "dashboard":
        _tab_key = "inventory_dashboard"
        if not (request.session.get("ims_unlocked") or request.session.get("ims_protected_tab") == _tab_key):
            request.session["ims_next"] = request.get_full_path()
            return redirect("core:password_gate")
        request.session.pop("ims_unlocked", None)
        request.session["ims_protected_tab"] = _tab_key
    else:
        request.session.pop("ims_protected_tab", None)

    ctx = {
        "active_tab": tab,
        "distributors": distributors,
    }

    if tab == "dashboard":
        period = request.GET.get("period", "شهريا")
        dist_name = request.GET.get("distributor", "الجميع")

        # Financial data
        profit_data = _get_profit(period, dist_name)
        ctx["profit_summary"] = profit_data["summary"]
        ctx["purchase_cost"] = profit_data["purchase_cost"]
        ctx["sales_revenue"] = profit_data["sales_revenue"]
        ctx["additional_costs"] = profit_data["additional_costs"]
        ctx["net_profit"] = profit_data["net_profit"]

        # Top products
        ctx["top_products"] = _get_product_sales_by_period(period, dist_name)

        # Low stock products
        ctx["low_stock_products"] = _get_low_stock_products()

        # Distributor-wise sales
        ctx["distributor_sales"] = _get_distributor_sales(period)

        # Quick stats
        ctx["total_factories"] = Factory.objects.count()
        ctx["total_customers"] = CustomerDistributorAccount.objects.count()
        ctx["total_wallets_balance"] = float(
            Wallet.objects.aggregate(total=Sum("current_balance"))["total"] or 0
        )
        ctx["total_receivables"] = float(
            CustomerDistributorAccount.objects.aggregate(total=Sum("current_balance"))["total"] or 0
        )
        ctx["total_payables"] = float(
            Factory.objects.aggregate(total=Sum("current_balance"))["total"] or 0
        )

        ctx["current_period"] = period
        ctx["current_distributor"] = dist_name
        ctx["period_choices"] = ["اسبوعيا", "شهريا", "سنويا"]
    else:
        # Product stock details
        q = request.GET.get("q", "").strip()
        qs = Product.objects.select_related("distributor").order_by("name")

        if tab != "all":
            try:
                dist_id = int(tab)
                distributor = get_object_or_404(Distributor, pk=dist_id)
                qs = qs.filter(distributor=distributor)
                ctx["current_distributor_obj"] = distributor
            except (ValueError, TypeError):
                tab = "all"
                ctx["active_tab"] = tab

        if q:
            qs = qs.filter(name__icontains=q)

        ctx["products"] = qs
        ctx["q"] = q

    return render(request, "core/inventory/module.html", ctx)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

_PERIOD_MAP = {
    "اسبوعيا": "week",
    "شهريا": "month",
    "سنويا": "year",
}


def _get_start_date(period):
    """Return start-of-period datetime based on Arabic period name."""
    now = datetime.datetime.now()
    if period == "اسبوعيا":
        start = now - datetime.timedelta(days=now.weekday())
        return start.replace(hour=0, minute=0, second=0, microsecond=0).date()
    elif period == "شهريا":
        return now.replace(day=1).date()
    elif period == "سنويا":
        return now.replace(month=1, day=1).date()
    return now.date()


def _get_product_sales_by_period(period, distributor_name):
    """Top products by total quantity sold in period."""
    start_date = _get_start_date(period)
    today = datetime.date.today()

    filters = {
        "bill__date__gte": start_date,
        "bill__date__lte": today,
    }
    if distributor_name != "الجميع":
        try:
            dist = Distributor.objects.get(name=distributor_name)
            filters["bill__distributor"] = dist
        except Distributor.DoesNotExist:
            return []

    results = (
        CustomerSalesBillItem.objects.filter(**filters)
        .values("product__name")
        .annotate(total_qty=Sum("quantity"))
        .order_by("-total_qty")
    )
    return [(r["product__name"], r["total_qty"]) for r in results]


def _get_profit(period, distributor_name):
    """Financial summary: purchases, sales, costs, total."""
    start_date = _get_start_date(period)
    today = datetime.date.today()
    date_filter = {"date__gte": start_date, "date__lte": today}

    # Purchases (all factories, not filtered by distributor)
    purchase_cost = (
        FactoryPurchaseBill.objects.filter(**date_filter)
        .aggregate(total=Sum("total_amount"))["total"]
        or Decimal("0")
    )

    # Sales
    sales_filter = dict(date_filter)
    if distributor_name != "الجميع":
        try:
            dist = Distributor.objects.get(name=distributor_name)
            sales_filter["distributor"] = dist
        except Distributor.DoesNotExist:
            pass

    sales_revenue = (
        CustomerSalesBill.objects.filter(**sales_filter)
        .aggregate(total=Sum("total_amount"))["total"]
        or Decimal("0")
    )

    # Additional costs
    additional_costs = (
        Cost.objects.filter(**date_filter)
        .aggregate(total=Sum("amount"))["total"]
        or Decimal("0")
    )

    total_balance = sales_revenue - (purchase_cost + additional_costs)

    return {
        "purchase_cost": round(float(purchase_cost), 2),
        "sales_revenue": round(float(sales_revenue), 2),
        "additional_costs": round(float(additional_costs), 2),
        "net_profit": round(float(total_balance), 2),
        "summary": [
            ("الشراء", round(float(purchase_cost), 2)),
            ("البيع", round(float(sales_revenue), 2)),
            ("التكاليف الاضافية", round(float(additional_costs), 2)),
            ("المجموع", round(float(total_balance), 2)),
        ],
    }


def _get_low_stock_products():
    """Products with available_quantity < low_stock_threshold."""
    from django.db.models import F

    return list(
        Product.objects.filter(available_quantity__lt=F("low_stock_threshold"))
        .select_related("distributor")
        .values_list("name", "available_quantity", "low_stock_threshold")
        .order_by("available_quantity")[:15]
    )


def _get_distributor_sales(period):
    """Sales breakdown by distributor for the given period."""
    start_date = _get_start_date(period)
    today = datetime.date.today()

    results = (
        CustomerSalesBill.objects.filter(date__gte=start_date, date__lte=today)
        .values("distributor__name")
        .annotate(total=Sum("total_amount"))
        .order_by("-total")
    )
    return [(r["distributor__name"], round(float(r["total"]), 2)) for r in results]
