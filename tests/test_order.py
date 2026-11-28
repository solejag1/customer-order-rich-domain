from dataclasses import FrozenInstanceError
import unittest

from order import DomainError, Order, OrderLine, Product, ThresholdDiscount


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.order = Order("ORDER-1", "CUSTOMER-1", ThresholdDiscount(100_000, 10))
        self.book = Product("BOOK-1", "Книга", 50_000)

    def test_empty_order(self):
        self.assertEqual(self.order.id, "ORDER-1")
        self.assertEqual(self.order.customer_id, "CUSTOMER-1")
        self.assertEqual(self.order.lines, ())
        self.assertEqual(self.order.amount, 0)
        self.assertEqual(self.order.discounted_amount, 0)

    def test_add_and_aggregate_by_sku(self):
        self.order.add_product(self.book, 2)
        self.order.add_product(Product("BOOK-1", "Книга", 50_000))
        self.assertEqual(len(self.order.lines), 1)
        self.assertEqual(self.order.lines[0].quantity, 3)
        self.assertEqual(self.order.amount, 150_000)
        self.assertEqual(self.order.discounted_amount, 135_000)

    def test_different_skus_are_separate_lines(self):
        self.order.add_product(self.book)
        self.order.add_product(Product("BOOK-2", "Книга", 50_000))
        self.assertEqual(len(self.order.lines), 2)

    def test_conflicting_product_data_leave_order_unchanged(self):
        self.order.add_product(self.book, 2)
        for product in (Product("BOOK-1", "Другая книга", 50_000),
                        Product("BOOK-1", "Книга", 60_000)):
            with self.subTest(product=product):
                with self.assertRaises(DomainError):
                    self.order.add_product(product)
                self.assertEqual(self.order.lines, (OrderLine(self.book, 2),))

    def test_exact_threshold_has_no_discount(self):
        self.order.add_product(self.book, 2)
        self.assertEqual(self.order.amount, 100_000)
        self.assertEqual(self.order.discounted_amount, 100_000)

    def test_discount_starts_one_kopeck_above_threshold(self):
        policy = ThresholdDiscount(100_000, 10)
        self.assertEqual(policy.apply(100_001), 90_001)

    def test_discount_rounds_half_kopeck_up(self):
        self.assertEqual(ThresholdDiscount(0, 50).apply(1), 1)
        self.assertEqual(ThresholdDiscount(0, 50).apply(3), 2)

    def test_zero_and_full_discount(self):
        self.assertEqual(ThresholdDiscount(0, 0).apply(123), 123)
        self.assertEqual(ThresholdDiscount(0, 100).apply(123), 0)

    def test_discount_disappears_after_removal(self):
        self.order.add_product(self.book, 3)
        self.assertEqual(self.order.discounted_amount, 135_000)
        self.order.remove_product(self.book.sku)
        self.assertEqual(self.order.discounted_amount, 100_000)

    def test_partial_removal(self):
        self.order.add_product(self.book, 3)
        self.order.remove_product(self.book.sku, 2)
        self.assertEqual(self.order.lines, (OrderLine(self.book, 1),))
        self.assertEqual(self.order.amount, 50_000)

    def test_full_removal_deletes_line(self):
        self.order.add_product(self.book, 5)
        self.order.remove_product(self.book.sku, 5)
        self.assertEqual(self.order.lines, ())
        self.assertEqual(self.order.amount, 0)

    def test_excessive_removal_is_atomic(self):
        self.order.add_product(self.book, 2)
        with self.assertRaises(DomainError):
            self.order.remove_product(self.book.sku, 3)
        self.assertEqual(self.order.lines, (OrderLine(self.book, 2),))

    def test_removing_missing_sku_fails(self):
        with self.assertRaises(DomainError):
            self.order.remove_product("MISSING")
        self.assertEqual(self.order.lines, ())

    def test_quantity_limit_for_new_and_existing_line(self):
        with self.assertRaises(DomainError):
            self.order.add_product(self.book, 6)
        self.assertEqual(self.order.lines, ())
        self.order.add_product(self.book, 5)
        with self.assertRaises(DomainError):
            self.order.add_product(self.book)
        self.assertEqual(self.order.lines[0].quantity, 5)

    def test_invalid_quantities_are_rejected(self):
        self.order.add_product(self.book, 2)
        for quantity in (0, -1, 6, 1.5, "2", True, None):
            with self.subTest(quantity=quantity):
                with self.assertRaises(DomainError):
                    self.order.add_product(self.book, quantity)
                with self.assertRaises(DomainError):
                    self.order.remove_product(self.book.sku, quantity)
                with self.assertRaises(DomainError):
                    OrderLine(self.book, quantity)
                self.assertEqual(self.order.lines, (OrderLine(self.book, 2),))

    def test_ten_lines_allow_existing_sku_but_reject_eleventh(self):
        products = [Product(f"P-{i}", f"Товар {i}", 100) for i in range(10)]
        for product in products:
            self.order.add_product(product)
        self.order.add_product(products[0], 4)
        snapshot = self.order.lines
        with self.assertRaises(DomainError):
            self.order.add_product(self.book)
        self.assertEqual(self.order.lines, snapshot)
        self.assertEqual(len(self.order.lines), 10)
        self.assertEqual(self.order.lines[0].quantity, 5)

    def test_full_removal_frees_slot(self):
        for i in range(10):
            self.order.add_product(Product(f"P-{i}", "Товар", 100))
        self.order.remove_product("P-0")
        self.order.add_product(self.book)
        self.assertEqual(len(self.order.lines), 10)
        self.assertNotIn("P-0", [line.product.sku for line in self.order.lines])

    def test_lines_are_immutable_snapshot(self):
        self.order.add_product(self.book)
        snapshot = self.order.lines
        with self.assertRaises(FrozenInstanceError):
            snapshot[0].quantity = 99
        with self.assertRaises(FrozenInstanceError):
            snapshot[0].product.price = 1
        self.order.add_product(self.book)
        self.assertEqual(snapshot[0].quantity, 1)
        self.assertEqual(self.order.lines[0].quantity, 2)

    def test_identifiers_are_read_only(self):
        with self.assertRaises(AttributeError):
            self.order.id = "OTHER"
        with self.assertRaises(AttributeError):
            self.order.customer_id = "OTHER"

    def test_standalone_line_cannot_become_empty_or_exceed_limit(self):
        line = OrderLine(self.book, 2)
        with self.assertRaises(DomainError):
            line.decrease(2)
        with self.assertRaises(DomainError):
            line.increase(4)
        self.assertEqual(line.quantity, 2)
        self.assertEqual(line.amount, 100_000)

    def test_invalid_identifiers_and_product_text(self):
        for value in ("", "   ", None, 123):
            with self.subTest(value=value):
                for factory in (
                    lambda: Order(value, "CUSTOMER"),
                    lambda: Order("ORDER", value),
                    lambda: Product(value, "Книга", 100),
                    lambda: Product("SKU", value, 100),
                    lambda: self.order.remove_product(value),
                ):
                    with self.assertRaises(DomainError):
                        factory()

    def test_invalid_money(self):
        for value in (-1, 0.5, True, "100", None):
            with self.subTest(value=value):
                with self.assertRaises(DomainError):
                    Product("SKU", "Товар", value)
                with self.assertRaises(DomainError):
                    ThresholdDiscount(value, 10)
                with self.assertRaises(DomainError):
                    ThresholdDiscount().apply(value)

    def test_zero_price_is_allowed(self):
        self.order.add_product(Product("FREE", "Подарок", 0), 5)
        self.assertEqual(self.order.amount, 0)
        self.assertEqual(self.order.discounted_amount, 0)

    def test_invalid_discount_percent(self):
        for percent in (-1, 101, 1.5, True, "10", None):
            with self.subTest(percent=percent):
                with self.assertRaises(DomainError):
                    ThresholdDiscount(100, percent)

    def test_invalid_product_and_policy_types(self):
        for value in (None, "product", {}):
            with self.subTest(value=value):
                with self.assertRaises(DomainError):
                    self.order.add_product(value)
                with self.assertRaises(DomainError):
                    OrderLine(value, 1)
        with self.assertRaises(DomainError):
            Order("ORDER", "CUSTOMER", discount=10)

    def test_default_discount_policy(self):
        order = Order("ORDER", "CUSTOMER")
        order.add_product(Product("SKU", "Товар", 1_000_100))
        self.assertEqual(order.discounted_amount, 900_090)


if __name__ == "__main__":
    unittest.main()
