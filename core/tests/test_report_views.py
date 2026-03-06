"""Tests for core.views.report_views — 8 PDF download endpoints."""

from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from core.models import (
    Customer,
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
    Product,
    Wallet,
)


class FactoryPDFViewTests(TestCase):
    def setUp(self):
        self.factory = Factory.objects.create(name="مصنع")
        self.dist = Distributor.objects.create(name="موزع")
        self.product = Product.objects.create(name="منتج", distributor=self.dist)
        self.wallet = Wallet.objects.create(name="خزنة", current_balance=5000)

        self.bill = FactoryPurchaseBill.objects.create(
            factory=self.factory, date=date(2024, 1, 1),
            total_amount=500, is_paid=False,
            balance_before=0, balance_after=500,
        )
        FactoryPurchaseBillItem.objects.create(
            bill=self.bill, product=self.product,
            quantity=10, price_per_item=50, discount_per_item=0,
        )

        self.pay = FactoryPay.objects.create(
            factory=self.factory, wallet=self.wallet, date=date(2024, 1, 5),
            amount_paid=200, balance_before=500, balance_after=300,
        )

        self.ret = FactoryReturn.objects.create(
            factory=self.factory, date=date(2024, 1, 10),
            total_amount=100, balance_before=300, balance_after=200,
        )
        FactoryReturnItem.objects.create(
            factory_return=self.ret, product=self.product,
            quantity=2, price_at_return=50,
        )

    def test_purchase_pdf(self):
        resp = self.client.get(
            reverse("core:factory_purchase_pdf", args=[self.bill.pk])
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        self.assertIn("factory_purchase_", resp["Content-Disposition"])

    def test_payment_pdf(self):
        resp = self.client.get(
            reverse("core:factory_payment_pdf", args=[self.pay.pk])
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")

    def test_return_pdf(self):
        resp = self.client.get(
            reverse("core:factory_return_pdf", args=[self.ret.pk])
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")

    def test_statement_pdf(self):
        resp = self.client.get(
            reverse("core:factory_statement_pdf", args=[self.factory.pk])
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")

    def test_purchase_pdf_404(self):
        resp = self.client.get(
            reverse("core:factory_purchase_pdf", args=[99999])
        )
        self.assertEqual(resp.status_code, 404)


class CustomerPDFViewTests(TestCase):
    def setUp(self):
        self.dist = Distributor.objects.create(name="موزع")
        self.cust = Customer.objects.create(name="عميل")
        self.acct = CustomerDistributorAccount.objects.create(
            customer=self.cust, distributor=self.dist,
        )
        self.product = Product.objects.create(name="منتج", distributor=self.dist)
        self.wallet = Wallet.objects.create(name="خزنة", current_balance=5000)

        self.bill = CustomerSalesBill.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 2, 1),
            total_amount=300, is_paid=False,
            balance_before=0, balance_after=300,
        )
        CustomerSalesBillItem.objects.create(
            bill=self.bill, product=self.product,
            quantity=5, price_per_item=60,
        )

        self.pay = CustomerPay.objects.create(
            customer=self.cust, distributor=self.dist, wallet=self.wallet,
            date=date(2024, 2, 5), amount_paid=100,
            balance_before=300, balance_after=200,
        )

        self.ret = CustomerReturn.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 2, 10),
            total_amount=60, balance_before=200, balance_after=140,
        )
        CustomerReturnItem.objects.create(
            customer_return=self.ret, product=self.product,
            quantity=1, price_at_return=60,
        )

    def test_sales_pdf(self):
        resp = self.client.get(
            reverse("core:customer_sales_pdf", args=[self.bill.pk])
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")

    def test_payment_pdf(self):
        resp = self.client.get(
            reverse("core:customer_payment_pdf", args=[self.pay.pk])
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")

    def test_return_pdf(self):
        resp = self.client.get(
            reverse("core:customer_return_pdf", args=[self.ret.pk])
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")

    def test_statement_pdf(self):
        resp = self.client.get(
            reverse("core:customer_statement_pdf", args=[self.dist.pk, self.acct.pk])
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")

    def test_sales_pdf_404(self):
        resp = self.client.get(
            reverse("core:customer_sales_pdf", args=[99999])
        )
        self.assertEqual(resp.status_code, 404)

    def test_statement_pdf_wrong_distributor(self):
        other_dist = Distributor.objects.create(name="other")
        resp = self.client.get(
            reverse("core:customer_statement_pdf", args=[other_dist.pk, self.acct.pk])
        )
        self.assertEqual(resp.status_code, 404)
