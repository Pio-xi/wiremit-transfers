import unittest
from decimal import Decimal

from fees import calculate_fee


class FeeTests(unittest.TestCase):
    def test_required_examples(self):
        cases = {
            "10.00": "2.00",
            "50.00": "2.00",
            "66.67": "2.00",
            "100.00": "3.00",
            "1000.00": "30.00",
        }
        for amount, expected in cases.items():
            with self.subTest(amount=amount):
                self.assertEqual(str(calculate_fee(Decimal(amount))), expected)

    def test_cent_rounding_and_first_fee_above_minimum(self):
        for amount, expected in [("66.83", "2.00"), ("66.84", "2.01"), ("67.50", "2.03")]:
            with self.subTest(amount=amount):
                self.assertEqual(str(calculate_fee(Decimal(amount))), expected)
