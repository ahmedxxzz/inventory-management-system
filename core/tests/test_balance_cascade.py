"""Tests for core.services.balance_cascade — factory & customer ledger replay."""

from datetime import date
from decimal import Decimal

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
from core.services.balance_cascade import (
    cascade_customer_balances,
    cascade_factory_balances,
)


class CascadeFactoryBalancesTests(TestCase):
    def setUp(self):
        self.factory = Factory.objects.create(name="مصنع")
        self.dist = Distributor.objects.create(name="موزع")
        self.product = Product.objects.create(name="منتج", distributor=self.dist)
        self.wallet = Wallet.objects.create(name="خزنة", current_balance=10000)

    def test_empty_factory(self):
        bal, qty = cascade_factory_balances(self.factory.pk)
        self.assertEqual(bal, 0.0)
        self.assertEqual(qty, 0)

    def test_single_unpaid_purchase(self):
        bill = FactoryPurchaseBill.objects.create(
            factory=self.factory, date=date(2024, 1, 1),
            total_amount=500, is_paid=False,
            balance_before=0, balance_after=0,
        )
        FactoryPurchaseBillItem.objects.create(
            bill=bill, product=self.product, quantity=10, price_per_item=50,
        )
        bal, qty = cascade_factory_balances(self.factory.pk)
        self.assertEqual(bal, 500.0)
        self.assertEqual(qty, 10)
        bill.refresh_from_db()
        self.assertEqual(float(bill.balance_before), 0.0)
        self.assertEqual(float(bill.balance_after), 500.0)

    def test_single_paid_purchase(self):
        bill = FactoryPurchaseBill.objects.create(
            factory=self.factory, date=date(2024, 1, 1),
            total_amount=500, is_paid=True,
            balance_before=0, balance_after=0,
        )
        FactoryPurchaseBillItem.objects.create(
            bill=bill, product=self.product, quantity=10, price_per_item=50,
        )
        bal, qty = cascade_factory_balances(self.factory.pk)
        self.assertEqual(bal, 0.0)
        self.assertEqual(qty, 10)

    def test_purchase_then_payment(self):
        bill = FactoryPurchaseBill.objects.create(
            factory=self.factory, date=date(2024, 1, 1),
            total_amount=1000, is_paid=False,
            balance_before=0, balance_after=0,
        )
        FactoryPurchaseBillItem.objects.create(
            bill=bill, product=self.product, quantity=20, price_per_item=50,
        )
        pay = FactoryPay.objects.create(
            factory=self.factory, date=date(2024, 1, 2),
            amount_paid=300, wallet=self.wallet,
            balance_before=0, balance_after=0,
        )
        bal, qty = cascade_factory_balances(self.factory.pk)
        self.assertEqual(bal, 700.0)
        self.assertEqual(qty, 20)
        pay.refresh_from_db()
        self.assertEqual(float(pay.balance_before), 1000.0)
        self.assertEqual(float(pay.balance_after), 700.0)

    def test_purchase_then_return(self):
        bill = FactoryPurchaseBill.objects.create(
            factory=self.factory, date=date(2024, 1, 1),
            total_amount=1000, is_paid=False,
            balance_before=0, balance_after=0,
        )
        FactoryPurchaseBillItem.objects.create(
            bill=bill, product=self.product, quantity=20, price_per_item=50,
        )
        ret = FactoryReturn.objects.create(
            factory=self.factory, date=date(2024, 1, 3),
            total_amount=250, balance_before=0, balance_after=0,
        )
        FactoryReturnItem.objects.create(
            factory_return=ret, product=self.product, quantity=5, price_at_return=50,
        )
        bal, qty = cascade_factory_balances(self.factory.pk)
        self.assertEqual(bal, 750.0)
        self.assertEqual(qty, 15)

    def test_multi_txn_same_date_sort_order(self):
        """purchase > payment > return — all same date, sorted by type_order then pk."""
        bill = FactoryPurchaseBill.objects.create(
            factory=self.factory, date=date(2024, 6, 1),
            total_amount=600, is_paid=False,
            balance_before=0, balance_after=0,
        )
        FactoryPurchaseBillItem.objects.create(
            bill=bill, product=self.product, quantity=6, price_per_item=100,
        )
        pay = FactoryPay.objects.create(
            factory=self.factory, date=date(2024, 6, 1),
            amount_paid=200, wallet=self.wallet,
            balance_before=0, balance_after=0,
        )
        ret = FactoryReturn.objects.create(
            factory=self.factory, date=date(2024, 6, 1),
            total_amount=100, balance_before=0, balance_after=0,
        )
        FactoryReturnItem.objects.create(
            factory_return=ret, product=self.product, quantity=1, price_at_return=100,
        )
        bal, qty = cascade_factory_balances(self.factory.pk)
        # purchase (0→600), payment (600→400), return (400→300)
        self.assertEqual(bal, 300.0)
        self.assertEqual(qty, 5)

    def test_last_purchase_date_set(self):
        FactoryPurchaseBill.objects.create(
            factory=self.factory, date=date(2024, 3, 15),
            total_amount=100, is_paid=False,
            balance_before=0, balance_after=0,
        )
        cascade_factory_balances(self.factory.pk)
        self.factory.refresh_from_db()
        self.assertEqual(self.factory.last_purchase_date, date(2024, 3, 15))

    def test_idempotency(self):
        bill = FactoryPurchaseBill.objects.create(
            factory=self.factory, date=date(2024, 1, 1),
            total_amount=500, is_paid=False,
            balance_before=0, balance_after=0,
        )
        FactoryPurchaseBillItem.objects.create(
            bill=bill, product=self.product, quantity=10, price_per_item=50,
        )
        bal1, qty1 = cascade_factory_balances(self.factory.pk)
        bal2, qty2 = cascade_factory_balances(self.factory.pk)
        self.assertEqual(bal1, bal2)
        self.assertEqual(qty1, qty2)


class CascadeCustomerBalancesTests(TestCase):
    def setUp(self):
        self.dist = Distributor.objects.create(name="موزع")
        self.cust = Customer.objects.create(name="عميل")
        self.acct = CustomerDistributorAccount.objects.create(
            customer=self.cust, distributor=self.dist,
        )
        self.product = Product.objects.create(name="منتج", distributor=self.dist)
        self.wallet = Wallet.objects.create(name="خزنة", current_balance=10000)

    def test_empty_account(self):
        bal, qty = cascade_customer_balances(self.cust.pk, self.dist.pk)
        self.assertEqual(bal, 0.0)
        self.assertEqual(qty, 0)

    def test_single_unpaid_sale(self):
        bill = CustomerSalesBill.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 2, 1),
            total_amount=300, is_paid=False,
            balance_before=0, balance_after=0,
        )
        CustomerSalesBillItem.objects.create(
            bill=bill, product=self.product, quantity=3, price_per_item=100,
        )
        bal, qty = cascade_customer_balances(self.cust.pk, self.dist.pk)
        self.assertEqual(bal, 300.0)
        self.assertEqual(qty, 3)

    def test_single_paid_sale(self):
        bill = CustomerSalesBill.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 2, 1),
            total_amount=300, is_paid=True,
            balance_before=0, balance_after=0,
        )
        CustomerSalesBillItem.objects.create(
            bill=bill, product=self.product, quantity=3, price_per_item=100,
        )
        bal, qty = cascade_customer_balances(self.cust.pk, self.dist.pk)
        self.assertEqual(bal, 0.0)
        self.assertEqual(qty, 3)

    def test_sale_then_payment(self):
        bill = CustomerSalesBill.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 1, 1),
            total_amount=500, is_paid=False,
            balance_before=0, balance_after=0,
        )
        CustomerSalesBillItem.objects.create(
            bill=bill, product=self.product, quantity=5, price_per_item=100,
        )
        pay = CustomerPay.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 1, 5),
            amount_paid=200, wallet=self.wallet,
            balance_before=0, balance_after=0,
        )
        bal, qty = cascade_customer_balances(self.cust.pk, self.dist.pk)
        self.assertEqual(bal, 300.0)
        self.assertEqual(qty, 5)

    def test_sale_then_return(self):
        bill = CustomerSalesBill.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 1, 1),
            total_amount=500, is_paid=False,
            balance_before=0, balance_after=0,
        )
        CustomerSalesBillItem.objects.create(
            bill=bill, product=self.product, quantity=5, price_per_item=100,
        )
        ret = CustomerReturn.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 1, 10),
            total_amount=100, balance_before=0, balance_after=0,
        )
        CustomerReturnItem.objects.create(
            customer_return=ret, product=self.product, quantity=1, price_at_return=100,
        )
        bal, qty = cascade_customer_balances(self.cust.pk, self.dist.pk)
        self.assertEqual(bal, 400.0)
        self.assertEqual(qty, 4)

    def test_last_payment_date_set(self):
        CustomerPay.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 5, 20),
            amount_paid=100, wallet=self.wallet,
            balance_before=0, balance_after=0,
        )
        cascade_customer_balances(self.cust.pk, self.dist.pk)
        self.acct.refresh_from_db()
        self.assertEqual(self.acct.last_payment_date, date(2024, 5, 20))
