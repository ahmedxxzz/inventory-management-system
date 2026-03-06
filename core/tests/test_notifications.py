"""Tests for core.services.notification_service — stale, late, low stock."""

from datetime import date, timedelta

from django.test import TestCase

from core.models import (
    Customer,
    CustomerDistributorAccount,
    Distributor,
    Factory,
    Notification,
    Product,
)
from core.services.notification_service import generate_all_notifications


class StaleFactoryTests(TestCase):
    def test_stale_factory_creates_notification(self):
        Factory.objects.create(
            name="old_factory",
            last_purchase_date=date.today() - timedelta(days=8),
        )
        generate_all_notifications()
        self.assertEqual(
            Notification.objects.filter(type=Notification.Type.STALE_FACTORY).count(), 1
        )

    def test_recent_factory_no_notification(self):
        Factory.objects.create(
            name="fresh",
            last_purchase_date=date.today() - timedelta(days=6),
        )
        generate_all_notifications()
        self.assertEqual(
            Notification.objects.filter(type=Notification.Type.STALE_FACTORY).count(), 0
        )

    def test_no_duplicate_unseen(self):
        f = Factory.objects.create(
            name="old",
            last_purchase_date=date.today() - timedelta(days=10),
        )
        generate_all_notifications()
        generate_all_notifications()  # second call
        self.assertEqual(
            Notification.objects.filter(
                type=Notification.Type.STALE_FACTORY, reference_id=f.pk,
            ).count(), 1
        )


class LatePaymentTests(TestCase):
    def setUp(self):
        self.dist = Distributor.objects.create(name="d")
        self.cust = Customer.objects.create(name="c")

    def test_late_payment_creates_notification(self):
        CustomerDistributorAccount.objects.create(
            customer=self.cust, distributor=self.dist,
            current_balance=500,
            last_payment_date=date.today() - timedelta(days=14),
        )
        generate_all_notifications()
        notes = Notification.objects.filter(type=Notification.Type.LATE_PAYMENT)
        self.assertEqual(notes.count(), 1)
        self.assertIn("2 أسابيع", notes.first().message)

    def test_zero_balance_skipped(self):
        CustomerDistributorAccount.objects.create(
            customer=self.cust, distributor=self.dist,
            current_balance=0,
            last_payment_date=date.today() - timedelta(days=30),
        )
        generate_all_notifications()
        self.assertEqual(
            Notification.objects.filter(type=Notification.Type.LATE_PAYMENT).count(), 0
        )

    def test_null_payment_date_skipped(self):
        CustomerDistributorAccount.objects.create(
            customer=self.cust, distributor=self.dist,
            current_balance=100, last_payment_date=None,
        )
        generate_all_notifications()
        self.assertEqual(
            Notification.objects.filter(type=Notification.Type.LATE_PAYMENT).count(), 0
        )

    def test_existing_unseen_updated(self):
        acct = CustomerDistributorAccount.objects.create(
            customer=self.cust, distributor=self.dist,
            current_balance=100,
            last_payment_date=date.today() - timedelta(days=14),
        )
        generate_all_notifications()
        # Second call should update, not create new
        generate_all_notifications()
        self.assertEqual(
            Notification.objects.filter(
                type=Notification.Type.LATE_PAYMENT, reference_id=acct.pk,
            ).count(), 1
        )


class LowStockTests(TestCase):
    def test_below_threshold_creates_notification(self):
        d = Distributor.objects.create(name="d")
        Product.objects.create(
            name="low", distributor=d,
            available_quantity=5, low_stock_threshold=20,
        )
        generate_all_notifications()
        self.assertEqual(
            Notification.objects.filter(type=Notification.Type.LOW_STOCK).count(), 1
        )

    def test_at_threshold_no_notification(self):
        d = Distributor.objects.create(name="d")
        Product.objects.create(
            name="ok", distributor=d,
            available_quantity=20, low_stock_threshold=20,
        )
        generate_all_notifications()
        self.assertEqual(
            Notification.objects.filter(type=Notification.Type.LOW_STOCK).count(), 0
        )

    def test_no_duplicate_unseen(self):
        d = Distributor.objects.create(name="d")
        p = Product.objects.create(
            name="low", distributor=d,
            available_quantity=5, low_stock_threshold=20,
        )
        generate_all_notifications()
        generate_all_notifications()
        self.assertEqual(
            Notification.objects.filter(
                type=Notification.Type.LOW_STOCK, reference_id=p.pk,
            ).count(), 1
        )
