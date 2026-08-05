"""Shared constants for the trading app."""

# NIFTY options are traded in fixed lot sizes. The user enters a number of lots
# in the strategy form; internally we convert to an absolute quantity using this.
# Keep this in one place so a lot-size change (as the exchange revises it) is a
# single-line edit instead of a scattered magic number.
NIFTY_LOT_SIZE = 75
