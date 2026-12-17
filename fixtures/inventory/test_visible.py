"""Public examples for stock reservation."""

import unittest

from target import reserve


class ReservationExamples(unittest.TestCase):
    def test_ship_two_items(self):
        stock = {"tape": 6, "ink": 2}
        self.assertIs(reserve(stock, [("tape", 4), ("ink", 1)]), True)
        self.assertEqual(stock, {"tape": 2, "ink": 1})

    def test_insufficient_units(self):
        stock = {"ink": 2}
        self.assertIs(reserve(stock, [("ink", 3)]), False)
        self.assertEqual(stock, {"ink": 2})

    def test_missing_item(self):
        stock = {"ink": 1}
        self.assertIs(reserve(stock, [("paper", 2)]), False)
        self.assertEqual(stock, {"ink": 1})

    def test_empty_order(self):
        stock = {"ink": 1}
        self.assertIs(reserve(stock, []), True)
        self.assertEqual(stock, {"ink": 1})
