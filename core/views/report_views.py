"""PDF report download views."""

from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404

from core.models import (
    CustomerDistributorAccount,
    CustomerPay,
    CustomerReturn,
    CustomerReturnItem,
    CustomerSalesBill,
    CustomerSalesBillItem,
    Distributor,
    Factory,
    FactoryPay,
    FactoryPurchaseBill,
    FactoryPurchaseBillItem,
    FactoryReturn,
    FactoryReturnItem,
)
from core.reports.factory_reports import (
    generate_payment_pdf as gen_factory_payment,
    generate_purchase_pdf as gen_factory_purchase,
    generate_return_pdf as gen_factory_return,
    generate_statement_pdf as gen_factory_statement,
)
from core.reports.customer_reports import (
    generate_payment_pdf as gen_customer_payment,
    generate_return_pdf as gen_customer_return,
    generate_sales_pdf as gen_customer_sales,
    generate_statement_pdf as gen_customer_statement,
)


def _pdf_response(pdf_bytes, filename):
    resp = HttpResponse(pdf_bytes, content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{filename}"'
    return resp


# =====================================================================
# Factory reports
# =====================================================================


def factory_purchase_pdf(request, pk):
    bill = get_object_or_404(
        FactoryPurchaseBill.objects.select_related("factory"), pk=pk
    )
    items = FactoryPurchaseBillItem.objects.filter(bill=bill).select_related("product")
    return _pdf_response(
        gen_factory_purchase(bill, items),
        f"factory_purchase_{pk}.pdf",
    )


def factory_payment_pdf(request, pk):
    pay = get_object_or_404(
        FactoryPay.objects.select_related("factory", "wallet"), pk=pk
    )
    return _pdf_response(
        gen_factory_payment(pay),
        f"factory_payment_{pk}.pdf",
    )


def factory_return_pdf(request, pk):
    ret = get_object_or_404(
        FactoryReturn.objects.select_related("factory"), pk=pk
    )
    items = FactoryReturnItem.objects.filter(factory_return=ret).select_related("product")
    return _pdf_response(
        gen_factory_return(ret, items),
        f"factory_return_{pk}.pdf",
    )


def factory_statement_pdf(request, pk):
    factory = get_object_or_404(Factory, pk=pk)
    transactions = _build_factory_transactions(factory)
    paid_purchases_total = FactoryPurchaseBill.objects.filter(
        factory=factory, is_paid=True,
    ).aggregate(total=Sum("total_amount"))["total"] or 0
    return _pdf_response(
        gen_factory_statement(factory, transactions, paid_purchases_total),
        f"factory_statement_{pk}.pdf",
    )


def _build_factory_transactions(factory):
    txns = []
    for p in FactoryPurchaseBill.objects.filter(factory=factory).order_by("-date", "-pk"):
        txns.append((p.total_amount, p.date, "buy"))
    for p in FactoryPay.objects.filter(factory=factory).order_by("-date", "-pk"):
        txns.append((p.amount_paid, p.date, "pay"))
    for r in FactoryReturn.objects.filter(factory=factory).order_by("-date", "-pk"):
        txns.append((r.total_amount, r.date, "return"))
    return txns


# =====================================================================
# Customer reports
# =====================================================================


def customer_sales_pdf(request, pk):
    bill = get_object_or_404(
        CustomerSalesBill.objects.select_related("customer", "distributor"), pk=pk
    )
    items = CustomerSalesBillItem.objects.filter(bill=bill).select_related("product")
    return _pdf_response(
        gen_customer_sales(bill, items, bill.distributor),
        f"customer_sales_{pk}.pdf",
    )


def customer_payment_pdf(request, pk):
    pay = get_object_or_404(
        CustomerPay.objects.select_related("customer", "distributor", "wallet"), pk=pk
    )
    return _pdf_response(
        gen_customer_payment(pay, pay.distributor),
        f"customer_payment_{pk}.pdf",
    )


def customer_return_pdf(request, pk):
    ret = get_object_or_404(
        CustomerReturn.objects.select_related("customer", "distributor"), pk=pk
    )
    items = CustomerReturnItem.objects.filter(customer_return=ret).select_related("product")
    return _pdf_response(
        gen_customer_return(ret, items, ret.distributor),
        f"customer_return_{pk}.pdf",
    )


def customer_statement_pdf(request, dist_id, pk):
    distributor = get_object_or_404(Distributor, pk=dist_id)
    account = get_object_or_404(
        CustomerDistributorAccount.objects.select_related("customer"),
        pk=pk, distributor=distributor,
    )
    customer = account.customer
    transactions = _build_customer_transactions(customer, distributor)
    paid_purchases_total = CustomerSalesBill.objects.filter(
        customer=customer, distributor=distributor, is_paid=True,
    ).aggregate(total=Sum("total_amount"))["total"] or 0
    return _pdf_response(
        gen_customer_statement(customer, distributor, account, transactions,
                               paid_purchases_total),
        f"customer_statement_{pk}.pdf",
    )


def _build_customer_transactions(customer, distributor):
    txns = []
    for s in CustomerSalesBill.objects.filter(
        customer=customer, distributor=distributor
    ).order_by("-date", "-pk"):
        txns.append((s.total_amount, s.date, "buy"))
    for p in CustomerPay.objects.filter(
        customer=customer, distributor=distributor
    ).order_by("-date", "-pk"):
        txns.append((p.amount_paid, p.date, "pay"))
    for r in CustomerReturn.objects.filter(
        customer=customer, distributor=distributor
    ).order_by("-date", "-pk"):
        txns.append((r.total_amount, r.date, "return"))
    return txns
