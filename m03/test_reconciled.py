import unittest

import shop_api


class ReconciledTests(unittest.TestCase):
    def setUp(self):
        shop_api.reset()
        self.order_id = shop_api.create_order({"book": 4})["id"]

    def test_same_code_twice(self):
        shop_api.apply_code(self.order_id, "HALF")
        with self.assertRaises(ValueError):
            shop_api.apply_code(self.order_id, "HALF")
        order = shop_api.get_order(self.order_id)
        self.assertEqual((order["total"], order["codes"]), (100, ["HALF"]))

    def test_two_codes(self):
        shop_api.apply_code(self.order_id, "SAVE10")
        with self.assertRaises(ValueError):
            shop_api.apply_code(self.order_id, "HALF")
        order = shop_api.get_order(self.order_id)
        self.assertEqual((order["total"], order["codes"]), (180, ["SAVE10"]))

    def test_cancel_twice(self):
        shop_api.cancel(self.order_id)
        with self.assertRaises(ValueError):
            shop_api.cancel(self.order_id)
        self.assertEqual(shop_api.get_order(self.order_id)["status"], "cancelled")

    def test_lowercase_code(self):
        with self.assertRaises(ValueError):
            shop_api.apply_code(self.order_id, "half")
        order = shop_api.get_order(self.order_id)
        self.assertEqual((order["total"], order["codes"]), (200, []))

    def test_edit_returned_order(self):
        returned = shop_api.get_order(self.order_id)
        returned["total"] = 0
        returned["codes"].append("HALF")
        order = shop_api.get_order(self.order_id)
        self.assertEqual((order["total"], order["codes"]), (200, []))


if __name__ == "__main__":
    unittest.main()
