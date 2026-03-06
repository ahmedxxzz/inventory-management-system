"""Tests for core.models — constraints, __str__, cascade/protect, enums."""

from datetime import date
from decimal import Decimal

from django.db import IntegrityError
from django.test import TestCase

from core.models import (
    Cost,
    Customer,
    CustomerDistributorAccount,
    CustomerPay,
    CustomerReturn,
    CustomerReturnItem,
    CustomerSalesBill,
    CustomerSalesBillItem,
    Distributor,
    EditLog,
    Factory,
    FactoryPay,
    FactoryPurchaseBill,
    FactoryPurchaseBillItem,
    FactoryReturn,
    FactoryReturnItem,
    Notification,
    Product,
    Wallet,
)


class DistributorModelTests(TestCase):
    def test_str(self):
        d = Distributor.objects.create(name="موزع1")
        self.assertEqual(str(d), "موزع1")

    def test_unique_name(self):
        Distributor.objects.create(name="unique")
        with self.assertRaises(IntegrityError):
            Distributor.objects.create(name="unique")


class WalletModelTests(TestCase):
    def test_str(self):
        w = Wallet.objects.create(name="خزنة1")
        self.assertEqual(str(w), "خزنة1")

    def test_default_balance(self):
        w = Wallet.objects.create(name="test")
        self.assertEqual(w.current_balance, Decimal("0.00"))

    def test_unique_name(self):
        Wallet.objects.create(name="w1")
        with self.assertRaises(IntegrityError):
            Wallet.objects.create(name="w1")


class FactoryModelTests(TestCase):
    def test_str(self):
        f = Factory.objects.create(name="مصنع1")
        self.assertEqual(str(f), "مصنع1")

    def test_defaults(self):
        f = Factory.objects.create(name="f")
        self.assertEqual(f.current_balance, Decimal("0.00"))
        self.assertEqual(f.current_quantity, 0)
        self.assertIsNone(f.last_purchase_date)

    def test_unique_name(self):
        Factory.objects.create(name="f1")
        with self.assertRaises(IntegrityError):
            Factory.objects.create(name="f1")


class ProductModelTests(TestCase):
    def test_str(self):
        d = Distributor.objects.create(name="d1")
        p = Product.objects.create(name="منتج", distributor=d)
        self.assertEqual(str(p), "منتج")

    def test_protect_distributor(self):
        d = Distributor.objects.create(name="d")
        Product.objects.create(name="p", distributor=d)
        from django.db.models import ProtectedError
        with self.assertRaises(ProtectedError):
            d.delete()


class CustomerModelTests(TestCase):
    def test_str(self):
        c = Customer.objects.create(name="عميل1")
        self.assertEqual(str(c), "عميل1")

    def test_unique_name(self):
        Customer.objects.create(name="c1")
        with self.assertRaises(IntegrityError):
            Customer.objects.create(name="c1")


class CustomerDistributorAccountTests(TestCase):
    def test_str(self):
        d = Distributor.objects.create(name="d")
        c = Customer.objects.create(name="c")
        acct = CustomerDistributorAccount.objects.create(customer=c, distributor=d)
        self.assertIn("c", str(acct))
        self.assertIn("d", str(acct))

    def test_unique_together(self):
        d = Distributor.objects.create(name="d")
        c = Customer.objects.create(name="c")
        CustomerDistributorAccount.objects.create(customer=c, distributor=d)
        with self.assertRaises(IntegrityError):
            CustomerDistributorAccount.objects.create(customer=c, distributor=d)


class FactoryPurchaseBillTests(TestCase):
    def setUp(self):
        self.factory = Factory.objects.create(name="f")

    def test_str(self):
        bill = FactoryPurchaseBill.objects.create(
            date=date.today(), total_amount=100, is_paid=False,
            balance_before=0, balance_after=100, factory=self.factory,
        )
        self.assertIn("f", str(bill))
        self.assertIn(str(bill.pk), str(bill))

    def test_cascade_delete_items(self):
        d = Distributor.objects.create(name="d")
        p = Product.objects.create(name="p", distributor=d)
        bill = FactoryPurchaseBill.objects.create(
            date=date.today(), total_amount=100, is_paid=False,
            balance_before=0, balance_after=100, factory=self.factory,
        )
        FactoryPurchaseBillItem.objects.create(
            bill=bill, product=p, quantity=10, price_per_item=10,
        )
        self.assertEqual(FactoryPurchaseBillItem.objects.count(), 1)
        bill.delete()
        self.assertEqual(FactoryPurchaseBillItem.objects.count(), 0)


class FactoryPayTests(TestCase):
    def test_str(self):
        f = Factory.objects.create(name="f")
        w = Wallet.objects.create(name="w")
        pay = FactoryPay.objects.create(
            date=date.today(), amount_paid=50, balance_before=100,
            balance_after=50, factory=f, wallet=w,
        )
        self.assertIn("f", str(pay))


class FactoryReturnTests(TestCase):
    def test_cascade_delete_items(self):
        f = Factory.objects.create(name="f")
        d = Distributor.objects.create(name="d")
        p = Product.objects.create(name="p", distributor=d)
        ret = FactoryReturn.objects.create(
            date=date.today(), total_amount=50, balance_before=100,
            balance_after=50, factory=f,
        )
        FactoryReturnItem.objects.create(
            factory_return=ret, product=p, quantity=5, price_at_return=10,
        )
        ret.delete()
        self.assertEqual(FactoryReturnItem.objects.count(), 0)


class CustomerSalesBillTests(TestCase):
    def test_cascade_delete_items(self):
        d = Distributor.objects.create(name="d")
        c = Customer.objects.create(name="c")
        p = Product.objects.create(name="p", distributor=d)
        bill = CustomerSalesBill.objects.create(
            date=date.today(), total_amount=200, is_paid=False,
            balance_before=0, balance_after=200, customer=c, distributor=d,
        )
        CustomerSalesBillItem.objects.create(
            bill=bill, product=p, quantity=20, price_per_item=10,
        )
        bill.delete()
        self.assertEqual(CustomerSalesBillItem.objects.count(), 0)


class CustomerReturnTests(TestCase):
    def test_cascade_delete_items(self):
        d = Distributor.objects.create(name="d")
        c = Customer.objects.create(name="c")
        p = Product.objects.create(name="p", distributor=d)
        ret = CustomerReturn.objects.create(
            date=date.today(), total_amount=50, balance_before=200,
            balance_after=150, customer=c, distributor=d,
        )
        CustomerReturnItem.objects.create(
            customer_return=ret, product=p, quantity=5, price_at_return=10,
        )
        ret.delete()
        self.assertEqual(CustomerReturnItem.objects.count(), 0)


class CostModelTests(TestCase):
    def test_str(self):
        w = Wallet.objects.create(name="w")
        c = Cost.objects.create(
            amount=100, date=date.today(), description="إيجار", wallet=w,
        )
        self.assertIn("إيجار", str(c))


class NotificationEnumTests(TestCase):
    def test_status_choices(self):
        self.assertEqual(Notification.Status.UNSEEN, "unseen")
        self.assertEqual(Notification.Status.SEEN, "seen")

    def test_type_choices(self):
        self.assertEqual(Notification.Type.LOW_STOCK, "low_stock")
        self.assertEqual(Notification.Type.STALE_FACTORY, "stale_factory")
        self.assertEqual(Notification.Type.LATE_PAYMENT, "late_payment")
        self.assertEqual(Notification.Type.GENERAL, "general")

    def test_str(self):
        n = Notification.objects.create(
            date=date.today(), message="test msg",
            type=Notification.Type.GENERAL,
        )
        self.assertIn("test msg", str(n))


class EditLogModelTests(TestCase):
    def test_str(self):
        e = EditLog.objects.create(
            table_name="Factories", record_id=1, field_name="name",
            old_value="old", new_value="new", edit_date=date.today(),
        )
        self.assertIn("Factories", str(e))
