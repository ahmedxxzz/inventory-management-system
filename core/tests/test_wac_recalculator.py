"""Tests for core.services.wac_recalculator — WAC formula & quantity replay."""

from datetime import date

from django.test import TestCase

from core.models import (
    Customer,
    CustomerReturn,
    CustomerReturnItem,
    CustomerSalesBill,
    CustomerSalesBillItem,
    Distributor,
    Factory,
    FactoryPurchaseBill,
    FactoryPurchaseBillItem,
    FactoryReturn,
    FactoryReturnItem,
    Product,
)
from core.services.wac_recalculator import recalculate_product_wac_and_quantity


class WACRecalculatorTests(TestCase):
    def setUp(self):
        self.dist = Distributor.objects.create(name="d")
        self.factory = Factory.objects.create(name="f")
        self.product = Product.objects.create(
            name="p", distributor=self.dist,
            weighted_average_cost=0, available_quantity=0,
        )
        self.cust = Customer.objects.create(name="c")

    def _make_purchase(self, qty, price, discount=0, bill_date=None):
        bill_date = bill_date or date(2024, 1, 1)
        bill = FactoryPurchaseBill.objects.create(
            factory=self.factory, date=bill_date,
            total_amount=qty * (price - discount), is_paid=False,
            balance_before=0, balance_after=0,
        )
        FactoryPurchaseBillItem.objects.create(
            bill=bill, product=self.product,
            quantity=qty, price_per_item=price, discount_per_item=discount,
        )
        return bill

    def test_no_events(self):
        wac, qty = recalculate_product_wac_and_quantity(self.product.pk)
        self.assertEqual(wac, 0.0)
        self.assertEqual(qty, 0)

    def test_single_purchase(self):
        self._make_purchase(10, 50)
        wac, qty = recalculate_product_wac_and_quantity(self.product.pk)
        self.assertEqual(wac, 50.0)
        self.assertEqual(qty, 10)

    def test_single_purchase_with_discount(self):
        self._make_purchase(10, 50, discount=5)
        wac, qty = recalculate_product_wac_and_quantity(self.product.pk)
        self.assertEqual(wac, 45.0)
        self.assertEqual(qty, 10)

    def test_two_purchases_weighted_average(self):
        self._make_purchase(10, 50, bill_date=date(2024, 1, 1))
        self._make_purchase(10, 70, bill_date=date(2024, 1, 2))
        wac, qty = recalculate_product_wac_and_quantity(self.product.pk)
        # (10*50 + 10*70) / 20 = 1200/20 = 60
        self.assertEqual(wac, 60.0)
        self.assertEqual(qty, 20)

    def test_purchase_then_factory_return(self):
        self._make_purchase(10, 50)
        ret = FactoryReturn.objects.create(
            factory=self.factory, date=date(2024, 1, 5),
            total_amount=250, balance_before=0, balance_after=0,
        )
        FactoryReturnItem.objects.create(
            factory_return=ret, product=self.product,
            quantity=3, price_at_return=50,
        )
        wac, qty = recalculate_product_wac_and_quantity(self.product.pk)
        self.assertEqual(wac, 50.0)  # unchanged
        self.assertEqual(qty, 7)

    def test_purchase_then_customer_sale(self):
        self._make_purchase(10, 50)
        bill = CustomerSalesBill.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 2, 1),
            total_amount=300, is_paid=False,
            balance_before=0, balance_after=0,
        )
        CustomerSalesBillItem.objects.create(
            bill=bill, product=self.product, quantity=4, price_per_item=75,
        )
        wac, qty = recalculate_product_wac_and_quantity(self.product.pk)
        self.assertEqual(wac, 50.0)  # unchanged
        self.assertEqual(qty, 6)

    def test_purchase_then_customer_return(self):
        self._make_purchase(10, 50)
        # Sell 4
        bill = CustomerSalesBill.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 2, 1),
            total_amount=300, is_paid=False,
            balance_before=0, balance_after=0,
        )
        CustomerSalesBillItem.objects.create(
            bill=bill, product=self.product, quantity=4, price_per_item=75,
        )
        # Return 2
        ret = CustomerReturn.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 2, 5),
            total_amount=150, balance_before=0, balance_after=0,
        )
        CustomerReturnItem.objects.create(
            customer_return=ret, product=self.product,
            quantity=2, price_at_return=75,
        )
        wac, qty = recalculate_product_wac_and_quantity(self.product.pk)
        self.assertEqual(wac, 50.0)  # unchanged
        self.assertEqual(qty, 8)  # 10 - 4 + 2

    def test_qty_zero_then_new_purchase(self):
        self._make_purchase(5, 40, bill_date=date(2024, 1, 1))
        # Sell all 5
        bill = CustomerSalesBill.objects.create(
            customer=self.cust, distributor=self.dist, date=date(2024, 1, 10),
            total_amount=250, is_paid=False,
            balance_before=0, balance_after=0,
        )
        CustomerSalesBillItem.objects.create(
            bill=bill, product=self.product, quantity=5, price_per_item=50,
        )
        # New purchase at different price
        self._make_purchase(10, 60, bill_date=date(2024, 2, 1))
        wac, qty = recalculate_product_wac_and_quantity(self.product.pk)
        # qty was 0, so WAC resets: (0*40 + 10*60) / 10 = 60
        self.assertEqual(wac, 60.0)
        self.assertEqual(qty, 10)

    def test_product_updated_in_db(self):
        self._make_purchase(10, 50)
        recalculate_product_wac_and_quantity(self.product.pk)
        self.product.refresh_from_db()
        self.assertEqual(float(self.product.weighted_average_cost), 50.0)
        self.assertEqual(self.product.available_quantity, 10)
