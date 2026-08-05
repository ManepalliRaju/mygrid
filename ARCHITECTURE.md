# Architecture

This document explains how a grid strategy runs end to end. It reflects the
actual code in `trading_app/views.py`, `trader.py`, `paper_trade_simulator.py`
and `real_trade_monitor.py`.

## Components

| Layer | Module | Responsibility |
|---|---|---|
| Web / UI | `trading_app/views.py`, `templates/` | Dashboard, strategy CRUD, live AJAX updates |
| Domain model | `trading_app/models.py` | `GridStrategy` (managed) and `Order` (unmanaged wrapper over the existing `orders` table) |
| Pure math | `trading_app/grid_math.py` | Rung prices, replacement buy/sell prices, realized P&L |
| Trading engine | `trader.py` (`NiftyOptionsSeller`) | `get_ltp`, `buy_option`, `sell_option`, `cancel_all_orders` |
| Persistence | `database.py` (`DatabaseManager`) | PostgreSQL order storage |
| Instruments | `instruments.py` (`InstrumentsManager`) | Symbol search, expiries, LTP lookup |
| Fill sync | `paper_trade_simulator.py` / `real_trade_monitor.py` | Marks orders COMPLETE (simulated vs. real) |

## Lifecycle of a strategy

1. **Create** (`strategy_create`)
   - The form takes lots; the view converts to absolute quantity using
     `NIFTY_LOT_SIZE`.
   - LTP is fetched and the grid base is snapped to the nearest gap.
   - The `GridStrategy` row is saved with status `PENDING`.

2. **Start** (`strategy_start`)
   - Status flips to `ACTIVE` and two daemon threads are launched:
     - **Grid placement thread** — places `grid_levels` SELL orders at
       `grid_level_price(base, i, gap)` and tags each order `STRATEGY_<pk>`.
     - **Monitor thread** (`_monitor_strategy_orders`) — see below.
   - A fill engine is started for the strategy's mode:
     - PAPER → `start_paper_trade_simulator()` (simulated fills)
     - REAL → `start_real_trade_monitor()` (syncs Zerodha order status)

3. **Monitor loop** (`_monitor_strategy_orders`, polls every 5s)
   - Finds this strategy's `COMPLETE` orders not yet processed.
   - **SELL filled →** place BUY at `next_buy_price(fill, gap, mult)`, tagging
     the new order with the entry price for later P&L.
   - **BUY filled →** place SELL at `next_sell_price(fill, gap, mult)`; if the
     BUY closed a prior SELL, add `realized_pnl(entry, exit, qty)` to the
     strategy's cumulative `realized_pnl`.
   - Stops when the strategy is deleted or leaves `ACTIVE`.

4. **Stop / Resume / Delete**
   - `stop` sets status `STOPPED` but leaves live orders in place.
   - `resume` returns a `STOPPED` strategy to `ACTIVE`.
   - `delete` cancels the strategy's open orders, then removes it.
   - `global_reset` cancels all orders, archives order history, and clears
     strategies.

## Order tagging

Orders are linked to strategies through the `tag` field:

```
STRATEGY_<pk>                     # placed by the grid
STRATEGY_<pk>|ENTRY_<price>       # replacement order, carries entry price for P&L
```

## Concurrency note

Placement and monitoring run in daemon threads inside the Django process. After
placing an order the code briefly waits (`time.sleep(0.2)`) for `database.py` to
insert the row before tagging it. This is intentional but timing-based; a future
improvement is to have the trader return the persisted row directly instead of
polling for it.
