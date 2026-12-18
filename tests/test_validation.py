import unittest
from unittest.mock import patch

from transaction_manager import Back, Cancel, amount_paid, ask, number_between, yes_no


class ValidationTests(unittest.TestCase):
    def test_valid_amounts(self):
        for raw, expected in [("0.01", 0.01), ("12", 12), ("01.5", 1.5), ("12.50", 12.5)]:
            with self.subTest(raw=raw):
                self.assertEqual(amount_paid(raw), expected)

    def test_invalid_amounts(self):
        for raw in ("", "0.00", "-1", "+2", "1.", ".5", "3.141", "1,000", "$5",
                    "nan", "Inf", "1e3", "１２", "9007199254740993", "9" * 400):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                amount_paid(raw)

    def test_year_width_and_range(self):
        year = number_between(1, 9999, 4, exact=True)
        self.assertEqual(year("0001"), 1)
        self.assertEqual(year("9999"), 9999)
        for raw in ("0000", "999", "10000", "20a4", "２０２４"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                year(raw)

    def test_month_bounds(self):
        month = number_between(1, 12, 2)
        self.assertEqual(month("1"), 1)
        self.assertEqual(month("12"), 12)
        for raw in ("00", "13", "001", "2.0", "-1", "²"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                month(raw)

    def test_yes_no(self):
        self.assertTrue(yes_no("Y"))
        self.assertFalse(yes_no("n"))
        with self.assertRaises(ValueError):
            yes_no("maybe")

    def test_prompt_retries_and_trims(self):
        with patch("builtins.input", side_effect=[" ", "maybe", " Y "]) as read, patch("builtins.print"):
            self.assertTrue(ask("Continue?", yes_no))
            self.assertEqual(read.call_count, 3)

    def test_navigation_before_validation(self):
        for value, error in [(" /BACK ", Back), (KeyboardInterrupt, Back), ("/Cancel", Cancel)]:
            with self.subTest(value=value), patch("builtins.input", side_effect=[value]), \
                    patch("builtins.print"), self.assertRaises(error):
                ask("Amount", amount_paid)
