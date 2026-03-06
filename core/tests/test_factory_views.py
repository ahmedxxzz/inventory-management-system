"""Tests for core.views.factory_views — purchase, payment, return, accounts."""

import json
from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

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


class FactoryPurchaseViewTests(TestCase):
    def setUp(self):
        self.factory = Factory.objects.create(name="مصنع")
        self.dist = Distributor.objects.create(name="موزع")
        self.product = Product.objects.create(
            name="منتج", distributor=self.dist,
            available_quantity=0, weighted_average_cost=0,
        )

    def test_get_purchase_form(self):
        resp = self.client.get(reverse("core:factory_module") + "?tab=purchase")
        self.assertEqual(resp.status_code, 200)

    def test_post_purchase_happy_path(self):
        items = json.dumps([{
            "product_name": "منتج",
            "distributor_name": "موزع",
            "quantity": 10,
            "price": "50.00",
            "discount": "0",
        }])
        resp = self.client.post(reverse("core:factory_save_purchase"), {
            "factory_id": self.factory.pk,
            "date": "2024-01-01",
            "is_paid": "0",
            "items": items,
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(FactoryPurchaseBill.objects.count(), 1)
        bill = FactoryPurchaseBill.objects.first()
        self.assertEqual(bill.total_amount, Decimal("500.00"))
        self.factory.refresh_from_db()
        self.assertEqual(self.factory.current_balance, Decimal("500.00"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_quantity, 10)

    def test_post_purchase_paid(self):
        items = json.dumps([{
            "product_name": "منتج",
            "distributor_name": "موزع",
            "quantity": 5,
            "price": "100.00",
        }])
        self.client.post(reverse("core:factory_save_purchase"), {
            "factory_id": self.factory.pk,
            "date": "2024-01-01",
            "is_paid": "1",
            "items": items,
        })
        self.factory.refresh_from_db()
        self.assertEqual(self.factory.current_balance, Decimal("0.00"))

    def test_post_purchase_empty_items(self):
        resp = self.client.post(reverse("core:factory_save_purchase"), {
            "factory_id": self.factory.pk,
            "date": "2024-01-01",
            "items": "[]",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(FactoryPurchaseBill.objects.count(), 0)

    def test_post_purchase_invalid_json(self):
        resp = self.client.post(reverse("core:factory_save_purchase"), {
            "factory_id": self.factory.pk,
            "date": "2024-01-01",
            "items": "not-json",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(FactoryPurchaseBill.objects.count(), 0)

    def test_purchase_auto_creates_product(self):
        items = json.dumps([{
            "product_name": "جديد",
            "distributor_name": "موزع",
            "quantity": 3,
            "price": "20.00",
        }])
        self.client.post(reverse("core:factory_save_purchase"), {
            "factory_id": self.factory.pk,
            "date": "2024-01-01",
            "items": items,
        })
        self.assertTrue(Product.objects.filter(name="جديد").exists())


class FactoryPaymentViewTests(TestCase):
    def setUp(self):
        self.factory = Factory.objects.create(name="مصنع", current_balance=1000)
        self.wallet = Wallet.objects.create(name="خزنة", current_balance=5000)

    def test_get_payment_form(self):
        resp = self.client.get(reverse("core:factory_module") + "?tab=payment")
        self.assertEqual(resp.status_code, 200)

    def test_post_payment_happy_path(self):
        resp = self.client.post(reverse("core:factory_save_payment"), {
            "factory_id": self.factory.pk,
            "wallet_id": self.wallet.pk,
            "amount": "300",
            "date": "2024-02-01",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(FactoryPay.objects.count(), 1)
        self.factory.refresh_from_db()
        self.assertEqual(self.factory.current_balance, Decimal("700.00"))
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.current_balance, Decimal("4700.00"))

    def test_post_payment_insufficient_wallet(self):
        resp = self.client.post(reverse("core:factory_save_payment"), {
            "factory_id": self.factory.pk,
            "wallet_id": self.wallet.pk,
            "amount": "6000",
            "date": "2024-02-01",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(FactoryPay.objects.count(), 0)

    def test_post_payment_zero_amount(self):
        resp = self.client.post(reverse("core:factory_save_payment"), {
            "factory_id": self.factory.pk,
            "wallet_id": self.wallet.pk,
            "amount": "0",
            "date": "2024-02-01",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(FactoryPay.objects.count(), 0)

    def test_post_payment_negative_amount(self):
        resp = self.client.post(reverse("core:factory_save_payment"), {
            "factory_id": self.factory.pk,
            "wallet_id": self.wallet.pk,
            "amount": "-100",
            "date": "2024-02-01",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(FactoryPay.objects.count(), 0)


class FactoryReturnViewTests(TestCase):
    def setUp(self):
        self.factory = Factory.objects.create(
            name="مصنع", current_balance=1000, current_quantity=20,
        )
        self.dist = Distributor.objects.create(name="موزع")
        self.product = Product.objects.create(
            name="منتج", distributor=self.dist, available_quantity=20,
        )

    def test_get_return_form(self):
        resp = self.client.get(reverse("core:factory_module") + "?tab=return")
        self.assertEqual(resp.status_code, 200)

    def test_post_return_happy_path(self):
        items = json.dumps([{
            "product_name": "منتج",
            "quantity": 5,
            "price": "50.00",
        }])
        resp = self.client.post(reverse("core:factory_save_return"), {
            "factory_id": self.factory.pk,
            "date": "2024-03-01",
            "reason": "عيب",
            "items": items,
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(FactoryReturn.objects.count(), 1)
        self.factory.refresh_from_db()
        self.assertEqual(self.factory.current_balance, Decimal("750.00"))
        self.assertEqual(self.factory.current_quantity, 15)
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_quantity, 15)

    def test_post_return_insufficient_qty(self):
        items = json.dumps([{
            "product_name": "منتج",
            "quantity": 25,
            "price": "50.00",
        }])
        resp = self.client.post(reverse("core:factory_save_return"), {
            "factory_id": self.factory.pk,
            "date": "2024-03-01",
            "items": items,
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(FactoryReturn.objects.count(), 0)

    def test_post_return_nonexistent_product(self):
        items = json.dumps([{
            "product_name": "لا_يوجد",
            "quantity": 1,
            "price": "10.00",
        }])
        resp = self.client.post(reverse("core:factory_save_return"), {
            "factory_id": self.factory.pk,
            "date": "2024-03-01",
            "items": items,
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(FactoryReturn.objects.count(), 0)


class FactoryAccountViewTests(TestCase):
    def setUp(self):
        session = self.client.session
        session["ims_unlocked"] = True
        session.save()

    def test_account_list(self):
        Factory.objects.create(name="f1")
        Factory.objects.create(name="f2")
        resp = self.client.get(reverse("core:factory_module") + "?tab=accounts")
        self.assertEqual(resp.status_code, 200)

    def test_account_list_search(self):
        Factory.objects.create(name="مصنع الشمس")
        Factory.objects.create(name="مصنع القمر")
        resp = self.client.get(reverse("core:factory_module") + "?tab=accounts&q=شمس")
        self.assertContains(resp, "مصنع الشمس")
        self.assertNotContains(resp, "مصنع القمر")

    def test_account_add_happy_path(self):
        resp = self.client.post(reverse("core:factory_account_add"), {
            "name": "new_factory",
            "balance": "0",
            "quantity": "0",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Factory.objects.filter(name="new_factory").exists())

    def test_account_add_duplicate(self):
        Factory.objects.create(name="dup")
        resp = self.client.post(reverse("core:factory_account_add"), {
            "name": "dup",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Factory.objects.filter(name="dup").count(), 1)

    def test_account_add_empty_name(self):
        resp = self.client.post(reverse("core:factory_account_add"), {
            "name": "",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Factory.objects.count(), 0)

    def test_account_detail(self):
        f = Factory.objects.create(name="f")
        resp = self.client.get(reverse("core:factory_account_detail", args=[f.pk]))
        self.assertEqual(resp.status_code, 200)


class FactoryTransactionDeleteTests(TestCase):
    def setUp(self):
        self.factory = Factory.objects.create(
            name="مصنع", current_balance=1000, current_quantity=10,
        )
        self.dist = Distributor.objects.create(name="موزع")
        self.product = Product.objects.create(
            name="منتج", distributor=self.dist, available_quantity=10,
        )
        self.wallet = Wallet.objects.create(name="خزنة", current_balance=4000)

    def test_delete_payment_restores_wallet(self):
        pay = FactoryPay.objects.create(
            factory=self.factory, wallet=self.wallet, date=date(2024, 1, 1),
            amount_paid=500, balance_before=1000, balance_after=500,
        )
        self.wallet.current_balance -= 500
        self.wallet.save()
        resp = self.client.post(
            reverse("core:factory_transaction_delete", args=["payment", pay.pk])
        )
        self.assertEqual(resp.status_code, 302)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.current_balance, Decimal("4000.00"))


class FactoryAPITests(TestCase):
    def test_api_factory_balance(self):
        f = Factory.objects.create(name="f", current_balance=1234)
        resp = self.client.get(reverse("core:api_factory_balance", args=[f.pk]))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("current_balance", data)

    def test_api_product_search(self):
        d = Distributor.objects.create(name="d")
        Product.objects.create(name="ABC Widget", distributor=d)
        resp = self.client.get(reverse("core:api_product_search"), {"q": "ABC"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(len(data) >= 1)
