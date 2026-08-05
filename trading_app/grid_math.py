"""
Pure grid-trading math.

These helpers contain no I/O, no database and no broker calls, so they can be
unit-tested in isolation. The trading views import them to compute order prices
and realized P&L, keeping the numeric logic in one auditable place.
"""


def grid_level_price(grid_base, level, grid_gap):
    """Price of the Nth SELL rung of the initial grid, rounded to 2 dp.

    level is 1-based: rung 1 sits one gap above the base.
    """
    return round(grid_base + (level * grid_gap), 2)


def next_buy_price(filled_price, grid_gap, grid_multiplier=1.0):
    """When a SELL fills, the replacement BUY is placed one (scaled) gap below."""
    return round(filled_price - (grid_gap * grid_multiplier), 2)


def next_sell_price(filled_price, grid_gap, grid_multiplier=1.0):
    """When a BUY fills, the replacement SELL is placed one (scaled) gap above."""
    return round(filled_price + (grid_gap * grid_multiplier), 2)


def realized_pnl(entry_price, exit_price, quantity):
    """Realized P&L for one SELL->BUY cycle.

    The strategy sells first (entry) then buys back (exit), so profit is
    (entry_price - exit_price) * quantity. A lower buy-back price yields a gain.
    """
    return (entry_price - exit_price) * quantity
