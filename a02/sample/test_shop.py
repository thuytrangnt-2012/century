"""Behaviour that the refactor must keep. The agent is not allowed to edit this file."""
import unittest

from shop.cart import subtotal
from shop.invoice import format_total, total
from shop.report import lines

ITEMS = [{"name": "Pen", "price": 2.5, "qty": 4}, {"name": "Laptop", "price": 1000, "qty": 2}]


class ShopTest(unittest.TestCase):
    def test_subtotal(self):
        self.assertEqual(subtotal(ITEMS), 2010)

    def test_total_includes_tax(self):
        self.assertEqual(total(ITEMS), 2211.0)

    def test_format(self):
        self.assertEqual(format_total(ITEMS), "2,211.00 USD")

    def test_report(self):
        self.assertEqual(lines(ITEMS), ["Pen: 11.00 USD", "Laptop: 2,200.00 USD"])


if __name__ == "__main__":
    unittest.main()
