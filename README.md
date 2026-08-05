# NIFTY Options Grid Trading System

A Django-based system for running **grid trading strategies** on NIFTY options, with a
built-in **Paper Trading** mode (simulated fills, no real orders) and a **Real Trading**
mode that places live orders on Zerodha. The mode is chosen per strategy with a simple
`emulation` flag.

> ⚠️ **Safety first:** always validate a strategy in Paper mode before switching to Real.
> Real mode places actual orders on NSE/BSE with real money and real risk.

---

## What it does

- Create a grid strategy on any NIFTY option (CE/PE) from a web dashboard.
- Places a ladder of SELL orders at `grid_base + i * grid_gap`.
- A background monitor watches for fills and places the opposite order to complete each
  grid cycle:
  - **SELL filled →** place a BUY at `filled_price - grid_gap * grid_multiplier`
  - **BUY filled →** place a SELL at `filled_price + grid_gap * grid_multiplier`
- Realized P&L is accumulated per strategy as cycles complete.
- All orders are persisted in PostgreSQL and viewable from the dashboard.

## Tech stack

- **Backend / web:** Django 4.2+
- **Broker:** Zerodha (Kite) — login automated via Selenium + TOTP
- **Database:** PostgreSQL (`psycopg2`)
- **Data:** pandas, NSE instruments dump

## Project layout

| File / module | Purpose |
|---|---|
| `trader.py` | Core trading engine — `NiftyOptionsSeller` (`get_ltp`, `buy_option`, `sell_option`, `cancel_all_orders`) |
| `database.py` | `DatabaseManager` — PostgreSQL persistence for orders |
| `instruments.py` | `InstrumentsManager` — NIFTY option instrument lookup / expiries |
| `kites_login.py` | Automated Zerodha login (Selenium + TOTP) → session token |
| `generate_totp.py` | Helper to generate a TOTP code from the secret key |
| `paper_trade_simulator.py` | Simulated fill engine for Paper mode |
| `real_trade_monitor.py` | Syncs live order status from Zerodha in Real mode |
| `fetch_all_nifty_options.py` | Downloads the current NIFTY option chain |
| `grid_web/` | Django project (settings, urls, wsgi/asgi) |
| `trading_app/` | Django app — models, views, forms, templates, URLs |

## Setup

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure environment** — copy the example and fill in your values:
   ```bash
   cp .env.example .env
   ```
   ```env
   ZERODHA_USER_ID=your_id
   ZERODHA_PASSWORD=your_password
   ZERODHA_TOTP_KEY=your_totp_secret

   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=paper_trading
   DB_USER=postgres
   DB_PASSWORD=your_db_password

   DJANGO_SECRET_KEY=change-me
   DEBUG=True
   ```

3. **Create the database tables**
   ```bash
   python database.py
   python manage.py migrate
   ```

4. **Run the web app**
   ```bash
   python manage.py runserver
   ```
   Open http://127.0.0.1:8000/ and create a strategy from the dashboard.

## Paper vs Real mode

| | Paper (`mode=PAPER`) | Real (`mode=REAL`) |
|---|---|---|
| Orders sent to broker | ❌ No | ✅ Yes (Zerodha) |
| Fills | Simulated by `paper_trade_simulator.py` | Real market fills |
| Money at risk | None | **Real** |
| Stored in PostgreSQL | ✅ | ✅ |

Mode is selected per strategy in the create form; internally it sets
`NiftyOptionsSeller(emulation=True)` for Paper and `emulation=False` for Real.

## Notes

- Lot size is defined once as `NIFTY_LOT_SIZE` in `trading_app/constants.py`.
- Timestamps are stored as naive IST (`USE_TZ = False`, `TIME_ZONE = Asia/Kolkata`).
- `.env`, database files, logs and instrument CSVs are gitignored — never commit secrets.
