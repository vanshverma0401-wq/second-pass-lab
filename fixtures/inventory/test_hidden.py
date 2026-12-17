"""Independent checks for order totals and atomicity."""

import unittest

from target import reserve


class ReservationChecks(unittest.TestCase):
    def test_two_lines_exceed_stock_together(self):
        stock = {"box": 7}
        self.assertIs(reserve(stock, [("box", 4), ("box", 4)]), False)
        self.assertEqual(stock, {"box": 7})

    def test_nonadjacent_shortage_preserves_all_counts(self):
        stock = {"box": 4, "tube": 8, "label": 0}
        order = [("box", 2), ("tube", 5), ("box", 3)]
        before = stock.copy()
        self.assertIs(reserve(stock, order), False)
        self.assertEqual(stock, before)

    def test_three_requests_exceed_available_units(self):
        stock = {"tube": 8}
        self.assertIs(reserve(stock, [("tube", 3)] * 3), False)
        self.assertEqual(stock, {"tube": 8})

    def test_exact_fill_across_lines(self):
        stock = {"box": 5, "tube": 3}
        order = [("box", 2), ("tube", 1), ("box", 3)]
        original = order.copy()
        self.assertIs(reserve(stock, order), True)
        self.assertEqual(stock, {"box": 0, "tube": 2})
        self.assertEqual(order, original)

    def test_unknown_item_after_valid_lines(self):
        stock = {"tube": 6, "Tape": 3}
        order = [("tube", 2), ("tube", 1), ("tape", 1)]
        self.assertIs(reserve(stock, order), False)
        self.assertEqual(stock, {"tube": 6, "Tape": 3})

    def test_consecutive_calls_use_current_balance(self):
        stock = {"box": 5}
        self.assertIs(reserve(stock, [("box", 2)]), True)
        self.assertIs(reserve(stock, [("box", 2), ("box", 2)]), False)
        self.assertEqual(stock, {"box": 3})
