"""Tests for core.reports — PDF generator functions produce valid output."""

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

from django.test import TestCase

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


class FactoryPDFGeneratorTests(TestCase):
    def setUp(self):
        self.factory = Factory.objects.create(
            name="مصنع", current_balance=500, current_quantity=10,
        )
        self.dist = Distributor.objects.create(name="موزع")
        self.product = Product.objects.create(name="منتج", distributor=self.dist)
        self.wallet = Wallet.objects.create(name="خزنة", current_balance=5000)

    def test_purchase_pdf_returns_valid_bytes(self):
        bill = FactoryPurchaseBill.objects.create(
            factory=self.factory, date=date(2024, 1, 1),
            total_amount=500, is_paid=False,
            balance_before=0, balance_after=500,
        )
        items = [FactoryPurchaseBillItem.objects.create(
            bill=bill, product=self.product,
            quantity=10, price_per_item=50, discount_per_item=0,
        )]
        pdf = gen_factory_purchase(bill, items)
        self.assertIsInstance(pdf, bytes)
        self.assertGreater(len(pdf), 100)
        self.assertTrue(pdf[:5].startswith(b"%PDF"))

    def test_payment_pdf_returns_valid_bytes(self):
        pay = FactoryPay.objects.create(
            factory=self.factory, wallet=self.wallet, date=date(2024, 1, 5),
            amount_paid=200, balance_before=500, balance_after=300,
        )
        pdf = gen_factory_payment(pay)
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf[:5].startswith(b"%PDF"))

    def test_return_pdf_returns_valid_bytes(self):
        ret = FactoryReturn.objects.create(
            factory=self.factory, date=date(2024, 1, 10),
            total_amount=100, balance_before=500, balance_after=400,
            reason="عيب",
        )
        items = [FactoryReturnItem.objects.create(
            factory_return=ret, product=self.product,
            quantity=2, price_at_return=50,
        )]
        pdf = gen_factory_return(ret, items)
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf[:5].startswith(b"%PDF"))

    def test_return_pdf_without_reason(self):
        ret = FactoryReturn.objects.create(
            factory=self.factory, date=date(2024, 1, 10),
            total_amount=100, balance_before=500, balance_after=400,
        )
        items = [FactoryReturnItem.objects.create(
            factory_return=ret, product=self.product,
            quantity=2, price_at_return=50,
        )]
        pdf = gen_factory_return(ret, items)
        self.assertTrue(pdf[:5].startswith(b"%PDF"))

    def test_statement_pdf_with_transactions(self):
        transactions = [
            (Decimal("500"), date(2024, 1, 1), "buy"),
        ]
        pdf = gen_factory_statement(self.factory, transactions, paid_purchases_total=0)
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf[:5].startswith(b"%PDF"))

    def test_statement_pdf_empty_transactions(self):
        pdf = gen_factory_statement(self.factory, [], paid_purchases_total=0)
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf[:5].startswith(b"%PDF"))


class CustomerPDFGeneratorTests(TestCase):
    def setUp(self):
        self.dist = Distributor.objects.create(name="موزع")
        self.cust = Customer.objects.create(name="عميل")
        self.acct = CustomerDistributorAccount.objects.create(
            customer=self.cust, distributor=self.dist,
            current_balance=300, current_quantity=5,
        )
        self.product = Product.objects.create(name="منتج", distributor=self.dist)
        self.wallet = Wallet.objects.create(name="خزنة", current_balance=5000)

    def test_sales_pdf_returns_valid_bytes(self):
        bill = CustomerSalesBill.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 2, 1),
            total_amount=300, is_paid=False,
            balance_before=0, balance_after=300,
        )
        items = [CustomerSalesBillItem.objects.create(
            bill=bill, product=self.product,
            quantity=5, price_per_item=60,
        )]
        pdf = gen_customer_sales(bill, items, self.dist)
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf[:5].startswith(b"%PDF"))

    def test_payment_pdf_returns_valid_bytes(self):
        pay = CustomerPay.objects.create(
            customer=self.cust, distributor=self.dist, wallet=self.wallet,
            date=date(2024, 2, 5), amount_paid=100,
            balance_before=300, balance_after=200,
        )
        pdf = gen_customer_payment(pay, self.dist)
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf[:5].startswith(b"%PDF"))

    def test_return_pdf_returns_valid_bytes(self):
        ret = CustomerReturn.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 2, 10),
            total_amount=60, balance_before=200, balance_after=140,
            reason="مرتجع",
        )
        items = [CustomerReturnItem.objects.create(
            customer_return=ret, product=self.product,
            quantity=1, price_at_return=60,
        )]
        pdf = gen_customer_return(ret, items, self.dist)
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf[:5].startswith(b"%PDF"))

    def test_statement_pdf_with_transactions(self):
        transactions = [
            (Decimal("300"), date(2024, 2, 1), "buy"),
        ]
        pdf = gen_customer_statement(self.cust, self.dist, self.acct, transactions,
                                     paid_purchases_total=0)
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf[:5].startswith(b"%PDF"))

    def test_statement_pdf_empty_transactions(self):
        pdf = gen_customer_statement(self.cust, self.dist, self.acct, [],
                                     paid_purchases_total=0)
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf[:5].startswith(b"%PDF"))
