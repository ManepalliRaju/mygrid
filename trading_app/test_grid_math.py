"""
Unit tests for the pure grid-trading math in grid_math.py.

These deliberately avoid Django, the database and the broker so they can run
with a plain `python -m unittest` and verify the numeric core in isolation.
"""
import unittest

from grid_math import (
    grid_level_price,
    next_buy_price,
    next_sell_price,
    realized_pnl,
)


class GridLevelPriceTests(unittest.TestCase):
    def test_first_rung_is_one_gap_above_base(self):
        self.assertEqual(grid_level_price(100.0, 1, 50.0), 150.0)

    def test_nth_rung(self):
        self.assertEqual(grid_level_price(100.0, 3, 50.0), 250.0)

    def test_rounds_to_two_decimals(self):
        self.assertEqual(grid_level_price(100.005, 1, 0.001), 100.01)


class ReplacementPriceTests(unittest.TestCase):
    def test_buy_is_placed_below_a_filled_sell(self):
        self.assertEqual(next_buy_price(200.0, 50.0), 150.0)

    def test_sell_is_placed_above_a_filled_buy(self):
        self.assertEqual(next_sell_price(200.0, 50.0), 250.0)

    def test_multiplier_widens_the_gap(self):
        self.assertEqual(next_buy_price(200.0, 50.0, grid_multiplier=2.0), 100.0)
        self.assertEqual(next_sell_price(200.0, 50.0, grid_multiplier=2.0), 300.0)

    def test_prices_are_rounded(self):
        self.assertEqual(next_sell_price(100.0, 33.333, 1.0), 133.33)


class RealizedPnlTests(unittest.TestCase):
    def test_buying_back_cheaper_is_a_profit(self):
        # Sold at 200, bought back at 150, 75 qty -> (200-150)*75 = 3750
        self.assertEqual(realized_pnl(200.0, 150.0, 75), 3750.0)

    def test_buying_back_dearer_is_a_loss(self):
        self.assertEqual(realized_pnl(150.0, 200.0, 75), -3750.0)

    def test_flat_cycle_is_zero(self):
        self.assertEqual(realized_pnl(200.0, 200.0, 75), 0.0)


if __name__ == '__main__':
    unittest.main()
