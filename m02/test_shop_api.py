import unittest

import shop_api


class ShopTestCase(unittest.TestCase):
    def setUp(self):
        shop_api.reset()

    def new_order(self, items=None):
        return shop_api.create_order(items or {"book": 2})["id"]


class CreateOrderTests(ShopTestCase):
    def test_new_order_has_items_total_and_status(self):
        order = shop_api.create_order({"pen": 3, "bag": 1})
        self.assertEqual(order["items"], {"pen": 3, "bag": 1})
        self.assertEqual(order["total"], 230)
        self.assertEqual(order["status"], "new")
        self.assertEqual(order["codes"], [])

    def test_ids_are_unique_and_orders_retrievable(self):
        first, second = self.new_order(), self.new_order({"pen": 1})
        self.assertNotEqual(first, second)
        self.assertEqual(shop_api.get_order(first)["total"], 100)
        self.assertEqual(shop_api.get_order(second)["total"], 10)

    def test_caller_changing_input_does_not_change_order(self):
        items = {"pen": 1}
        order_id = shop_api.create_order(items)["id"]
        items["pen"] = 99
        self.assertEqual(shop_api.get_order(order_id)["items"], {"pen": 1})

    def test_empty_order_rejected(self):
        with self.assertRaises(ValueError):
            shop_api.create_order({})

    def test_unknown_item_rejected(self):
        with self.assertRaises(ValueError):
            shop_api.create_order({"pen": 1, "car": 1})

    def test_zero_quantity_rejected(self):
        with self.assertRaises(ValueError):
            shop_api.create_order({"pen": 0})

    def test_negative_quantity_rejected(self):
        with self.assertRaises(ValueError):
            shop_api.create_order({"bag": 1, "pen": -5})

    def test_fractional_quantity_rejected(self):
        with self.assertRaises((ValueError, TypeError)):
            shop_api.create_order({"pen": 1.5})

    def test_reset_forgets_orders(self):
        order_id = self.new_order()
        shop_api.reset()
        with self.assertRaises(KeyError):
            shop_api.get_order(order_id)


class ApplyCodeTests(ShopTestCase):
    def test_save10(self):
        self.assertEqual(shop_api.apply_code(self.new_order(), "SAVE10")["total"], 90)

    def test_half(self):
        self.assertEqual(shop_api.apply_code(self.new_order(), "HALF")["total"], 50)

    def test_unknown_code_leaves_order_unchanged(self):
        order_id = self.new_order()
        with self.assertRaises(ValueError):
            shop_api.apply_code(order_id, "FREE")
        order = shop_api.get_order(order_id)
        self.assertEqual((order["total"], order["codes"]), (100, []))

    def test_same_code_cannot_discount_twice(self):
        order_id = self.new_order()
        shop_api.apply_code(order_id, "HALF")
        try:
            shop_api.apply_code(order_id, "HALF")
        except ValueError:
            pass
        self.assertEqual(shop_api.get_order(order_id)["total"], 50)

    def test_paid_order_total_cannot_change(self):
        order_id = self.new_order()
        shop_api.pay(order_id)
        with self.assertRaises(ValueError):
            shop_api.apply_code(order_id, "HALF")
        self.assertEqual(shop_api.get_order(order_id)["total"], 100)

    def test_cancelled_order_rejects_code(self):
        order_id = self.new_order()
        shop_api.cancel(order_id)
        with self.assertRaises(ValueError):
            shop_api.apply_code(order_id, "SAVE10")


class PayAndCancelTests(ShopTestCase):
    def test_pay_new_order(self):
        order_id = self.new_order()
        self.assertEqual(shop_api.pay(order_id)["status"], "paid")
        self.assertEqual(shop_api.get_order(order_id)["status"], "paid")

    def test_cannot_pay_twice(self):
        order_id = self.new_order()
        shop_api.pay(order_id)
        with self.assertRaises(ValueError):
            shop_api.pay(order_id)

    def test_cancel_new_order(self):
        order_id = self.new_order()
        self.assertEqual(shop_api.cancel(order_id)["status"], "cancelled")

    def test_cannot_pay_cancelled_order(self):
        order_id = self.new_order()
        shop_api.cancel(order_id)
        with self.assertRaises(ValueError):
            shop_api.pay(order_id)

    def test_paid_order_cannot_be_cancelled_without_refund(self):
        # The service has no refund step, so cancelling would lose the payment.
        order_id = self.new_order()
        shop_api.pay(order_id)
        with self.assertRaises(ValueError):
            shop_api.cancel(order_id)
        self.assertEqual(shop_api.get_order(order_id)["status"], "paid")

    def test_missing_order_raises_key_error(self):
        for action in (shop_api.get_order, shop_api.pay, shop_api.cancel):
            with self.subTest(action=action.__name__), self.assertRaises(KeyError):
                action(999)
        with self.assertRaises(KeyError):
            shop_api.apply_code(999, "HALF")


if __name__ == "__main__":
    unittest.main()
