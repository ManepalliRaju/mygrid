# NIFTY Options Trading System

**Unified system for both Paper Trading and Real Trading with a simple emulation flag.**

## Quick Reference

### Paper Trading (Default)
```python
from paper_trader import NiftyOptionsTrader

# Paper trading (simulated, no real orders)
trader = NiftyOptionsTrader(emulation=True)  # or just NiftyOptionsTrader()

trader.place_limit_order(
    tradingsymbol="NIFTY2411924500CE",
    transaction_type="BUY",
    quantity=50,
    price=150.00
)
```

### Real Trading
```python
from paper_trader import NiftyOptionsTrader

# ⚠️ REAL TRADING - Places actual orders on Zerodha
trader = NiftyOptionsTrader(emulation=False)

trader.place_limit_order(
    tradingsymbol="NIFTY2411924500CE",
    transaction_type="BUY",
    quantity=50,
    price=150.00
)
```

## Features

✅ **Dual Mode** - Paper trading (`emulation=True`) or Real trading (`emulation=False`)  
✅ **Limit Orders** - Place limit buy/sell orders  
✅ **Market Orders** - Quick execution at current price  
✅ **Live Market Data** - Real option prices from Kite API  
✅ **PostgreSQL Storage** - All orders tracked in database  
✅ **Position Tracking** - Monitor portfolio  
✅ **Order Book** - View order history  

## Setup

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure .env**
   ```env
   ZERODHA_USER_ID=your_id
   ZERODHA_PASSWORD=your_password
   ZERODHA_TOTP_KEY=your_totp_key
   
   DB_HOST=localhost
   DB_NAME=paper_trading
   DB_USER=postgres
   DB_PASSWORD=your_password
   ```

3. **Setup Database**
   ```bash
   python database.py
   ```

4. **Run Example**
   ```bash
   python example_usage.py
   ```

## API Reference

### Initialize Trader

```python
# Paper trading (default)
trader = NiftyOptionsTrader()

# Real trading
trader = NiftyOptionsTrader(emulation=False)
```

### Place Limit Order

```python
order_id = trader.place_limit_order(
    tradingsymbol="NIFTY2411924500CE",  # Option symbol
    transaction_type="BUY",              # or "SELL"
    quantity=50,                         # Number of lots
    price=150.00,                        # Limit price
    product="MIS",                       # "MIS" or "NRML"
    tag="my_order"                       # Optional tag
)
```

### Place Market Order

```python
order_id = trader.place_market_order(
    tradingsymbol="NIFTY2411924500CE",
    transaction_type="BUY",
    quantity=50,
    product="MIS"
)
```

### View Orders & Positions

```python
trader.get_orderbook()   # View all orders
trader.get_positions()   # View open positions
```

## Important Notes

### Paper Trading Mode (`emulation=True`)
- ✅ Orders stored in PostgreSQL
- ✅ No real money involved
- ✅ Safe for testing strategies
- ✅ Uses live market data for realistic simulation

### Real Trading Mode (`emulation=False`)
- ⚠️ **Places actual orders on Zerodha Kite**
- ⚠️ **Real money and real risk**
- ⚠️ Orders are executed live on NSE/BSE
- ⚠️ Also stores orders in database for tracking

## Files

- `paper_trader.py` - Main trading engine (renamed from PaperTrader to NiftyOptionsTrader)
- `kites_login.py` - Zerodha login automation
- `market_data.py` - Live market data fetcher
- `database.py` - PostgreSQL database manager
- `example_usage.py` - Usage examples

## Database Schema

All orders (both paper and real) are stored in PostgreSQL for tracking:

- **orders** - Order history
- **positions** - Current positions
- **trades** - Execution log
- **portfolio** - Account summary

---

**⚠️ Safety First**: Always test with paper trading (`emulation=True`) before switching to real trading (`emulation=False`)!
