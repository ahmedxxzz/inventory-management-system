"""Tests for core.views.customer_views — sales, payment, return, accounts."""

import json
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from core.models import (
    Customer,
    CustomerDistributorAccount,
    CustomerPay,
    CustomerReturn,
    CustomerSalesBill,
    CustomerSalesBillItem,
    Distributor,
    Product,
    Wallet,
)


class CustomerSalesViewTests(TestCase):
    def setUp(self):
        self.dist = Distributor.objects.create(name="موزع")
        self.cust = Customer.objects.create(name="عميل")
        self.acct = CustomerDistributorAccount.objects.create(
            customer=self.cust, distributor=self.dist,
        )
        self.product = Product.objects.create(
            name="منتج", distributor=self.dist, available_quantity=50,
        )

    def test_get_sales_form(self):
        resp = self.client.get(
            reverse("core:customer_module", args=[self.dist.pk]) + "?tab=sales"
        )
        self.assertEqual(resp.status_code, 200)

    def test_post_sales_happy_path(self):
        items = json.dumps([{
            "product_name": "منتج",
            "quantity": 5,
            "price": "100.00",
            "discount": "0",
        }])
        resp = self.client.post(
            reverse("core:customer_save_sales", args=[self.dist.pk]),
            {"customer_id": self.cust.pk, "date": "2024-03-01",
             "is_paid": "0", "items": items},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(CustomerSalesBill.objects.count(), 1)
        self.acct.refresh_from_db()
        self.assertEqual(self.acct.current_balance, Decimal("500.00"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_quantity, 45)

    def test_post_sales_paid(self):
        items = json.dumps([{
            "product_name": "منتج",
            "quantity": 3,
            "price": "100.00",
        }])
        self.client.post(
            reverse("core:customer_save_sales", args=[self.dist.pk]),
            {"customer_id": self.cust.pk, "date": "2024-03-01",
             "is_paid": "1", "items": items},
        )
        self.acct.refresh_from_db()
        self.assertEqual(self.acct.current_balance, Decimal("0.00"))

    def test_post_sales_insufficient_stock(self):
        items = json.dumps([{
            "product_name": "منتج",
            "quantity": 100,
            "price": "10.00",
        }])
        resp = self.client.post(
            reverse("core:customer_save_sales", args=[self.dist.pk]),
            {"customer_id": self.cust.pk, "date": "2024-03-01",
             "items": items},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(CustomerSalesBill.objects.count(), 0)

    def test_post_sales_wrong_distributor_product(self):
        other_dist = Distributor.objects.create(name="آخر")
        Product.objects.create(
            name="خاص", distributor=other_dist, available_quantity=100,
        )
        items = json.dumps([{
            "product_name": "خاص",
            "quantity": 1,
            "price": "10.00",
        }])
        resp = self.client.post(
            reverse("core:customer_save_sales", args=[self.dist.pk]),
            {"customer_id": self.cust.pk, "date": "2024-03-01",
             "items": items},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(CustomerSalesBill.objects.count(), 0)

    def test_post_sales_empty_items(self):
        resp = self.client.post(
            reverse("core:customer_save_sales", args=[self.dist.pk]),
            {"customer_id": self.cust.pk, "date": "2024-03-01",
             "items": "[]"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(CustomerSalesBill.objects.count(), 0)


class CustomerPaymentViewTests(TestCase):
    def setUp(self):
        self.dist = Distributor.objects.create(name="موزع")
        self.cust = Customer.objects.create(name="عميل")
        self.acct = CustomerDistributorAccount.objects.create(
            customer=self.cust, distributor=self.dist, current_balance=1000,
        )
        self.wallet = Wallet.objects.create(name="خزنة", current_balance=500)

    def test_get_payment_form(self):
        resp = self.client.get(
            reverse("core:customer_module", args=[self.dist.pk]) + "?tab=payment"
        )
        self.assertEqual(resp.status_code, 200)

    def test_post_payment_happy_path(self):
        resp = self.client.post(
            reverse("core:customer_save_payment", args=[self.dist.pk]),
            {"customer_id": self.cust.pk, "wallet_id": self.wallet.pk,
             "amount": "300", "date": "2024-04-01"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(CustomerPay.objects.count(), 1)
        self.acct.refresh_from_db()
        self.assertEqual(self.acct.current_balance, Decimal("700.00"))
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.current_balance, Decimal("800.00"))

    def test_post_payment_zero_amount(self):
        resp = self.client.post(
            reverse("core:customer_save_payment", args=[self.dist.pk]),
            {"customer_id": self.cust.pk, "wallet_id": self.wallet.pk,
             "amount": "0", "date": "2024-04-01"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(CustomerPay.objects.count(), 0)


class CustomerReturnViewTests(TestCase):
    def setUp(self):
        self.dist = Distributor.objects.create(name="موزع")
        self.cust = Customer.objects.create(name="عميل")
        self.acct = CustomerDistributorAccount.objects.create(
            customer=self.cust, distributor=self.dist,
            current_balance=500, current_quantity=10,
        )
        self.product = Product.objects.create(
            name="منتج", distributor=self.dist, available_quantity=10,
        )
        # Create a prior sale so the return validation passes
        bill = CustomerSalesBill.objects.create(
            date="2024-04-01", total_amount=100, customer=self.cust,
            distributor=self.dist, balance_before=0, balance_after=100,
        )
        CustomerSalesBillItem.objects.create(
            quantity=5, price_per_item=20, product=self.product, bill=bill,
        )

    def test_post_return_happy_path(self):
        items = json.dumps([{
            "product_name": "منتج",
            "quantity": 3,
            "price": "50.00",
        }])
        resp = self.client.post(
            reverse("core:customer_save_return", args=[self.dist.pk]),
            {"customer_id": self.cust.pk, "date": "2024-05-01",
             "reason": "تلف", "items": items},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(CustomerReturn.objects.count(), 1)
        self.acct.refresh_from_db()
        self.assertEqual(self.acct.current_balance, Decimal("350.00"))
        self.assertEqual(self.acct.current_quantity, 7)
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_quantity, 13)


class CustomerAccountViewTests(TestCase):
    def setUp(self):
        self.dist = Distributor.objects.create(name="موزع")
        session = self.client.session
        session["ims_unlocked"] = True
        session.save()

    def test_account_list(self):
        resp = self.client.get(
            reverse("core:customer_module", args=[self.dist.pk]) + "?tab=accounts"
        )
        self.assertEqual(resp.status_code, 200)

    def test_account_add_happy_path(self):
        resp = self.client.post(
            reverse("core:customer_account_add", args=[self.dist.pk]),
            {"name": "new_customer", "balance": "0", "quantity": "0"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Customer.objects.filter(name="new_customer").exists())
        self.assertEqual(CustomerDistributorAccount.objects.count(), 1)

    def test_account_add_duplicate(self):
        cust = Customer.objects.create(name="dup")
        CustomerDistributorAccount.objects.create(
            customer=cust, distributor=self.dist,
        )
        resp = self.client.post(
            reverse("core:customer_account_add", args=[self.dist.pk]),
            {"name": "dup", "balance": "0", "quantity": "0"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(CustomerDistributorAccount.objects.count(), 1)

    def test_account_add_empty_name(self):
        resp = self.client.post(
            reverse("core:customer_account_add", args=[self.dist.pk]),
            {"name": ""},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(CustomerDistributorAccount.objects.count(), 0)

    def test_same_customer_two_distributors(self):
        dist2 = Distributor.objects.create(name="موزع2")
        self.client.post(
            reverse("core:customer_account_add", args=[self.dist.pk]),
            {"name": "shared", "balance": "0", "quantity": "0"},
        )
        self.client.post(
            reverse("core:customer_account_add", args=[dist2.pk]),
            {"name": "shared", "balance": "0", "quantity": "0"},
        )
        self.assertEqual(Customer.objects.filter(name="shared").count(), 1)
        self.assertEqual(CustomerDistributorAccount.objects.count(), 2)

    def test_account_detail(self):
        cust = Customer.objects.create(name="c")
        acct = CustomerDistributorAccount.objects.create(
            customer=cust, distributor=self.dist,
        )
        resp = self.client.get(
            reverse("core:customer_account_detail", args=[self.dist.pk, acct.pk])
        )
        self.assertEqual(resp.status_code, 200)


class CustomerAPITests(TestCase):
    def test_api_customer_balance(self):
        dist = Distributor.objects.create(name="d")
        cust = Customer.objects.create(name="c")
        CustomerDistributorAccount.objects.create(
            customer=cust, distributor=dist, current_balance=999,
        )
        resp = self.client.get(
            reverse("core:api_customer_balance", args=[cust.pk, dist.pk])
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("current_balance", resp.json())
