# NIFTY Options Grid Trading - Complete A-to-Z Guide

## 📚 Table of Contents

1. [Project Overview](#project-overview)
2. [Architecture & File Structure](#architecture--file-structure)
3. [Authentication Flow](#authentication-flow)
4. [Data Fetching & Management](#data-fetching--management)
5. [Django Integration](#django-integration)
6. [Order Placement Flow](#order-placement-flow)
7. [Paper Trading System](#paper-trading-system)
8. [Real Trading System](#real-trading-system)
9. [Import Dependencies](#import-dependencies)
10. [Complete User Journey](#complete-user-journey)

---

## 1. Project Overview

### What This Project Does
Automated grid trading system for NIFTY options that:
- Places multiple orders at different price levels (grid)
- Automatically replaces filled orders to maintain the grid
- Supports both Paper (simulated) and Real (live) trading
- Provides web interface for strategy management

### Technology Stack
- **Backend**: Django (Python web framework)
- **Database**: PostgreSQL
- **Trading API**: Zerodha Kite
- **Frontend**: HTML/CSS/JavaScript (minimal)

---

## 2. Architecture & File Structure

### Core Files (Non-Django)

```
d:\nifty_option_grid\
│
├── kites_login.py          # Zerodha authentication
├── generate_totp.py        # TOTP code generation
├── database.py             # PostgreSQL operations
├── trader.py               # Order placement logic
├── instruments.py          # Instrument data management
├── fetch_all_nifty_options.py  # Data fetcher
├── paper_trade_simulator.py    # Paper trading automation
└── real_trade_monitor.py       # Real trading automation
```

### Django Files

```
d:\nifty_option_grid\
│
├── manage.py               # Django CLI
├── grid_web/               # Django project settings
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
└── trading_app/            # Main Django app
    ├── models.py           # Database models
    ├── views.py            # Request handlers
    ├── forms.py            # Web forms
    ├── urls.py             # URL routing
    ├── templates/          # HTML templates
    └── static/             # CSS/JS files
```

### Data Files

```
├── instruments.csv         # All Zerodha instruments
├── all_nifty_options.csv   # NIFTY options only
├── .env                    # Environment variables
└── django_app.log          # Application logs
```

---

## 3. Authentication Flow

### Step-by-Step Login Process

#### File: `kites_login.py`

```python
def login_and_get_enctoken():
    # 1. User provides credentials
    user_id = input("User ID: ")
    password = getpass("Password: ")
    totp_secret = input("TOTP Secret: ")
    
    # 2. Generate TOTP code
    totp_code = generate_totp_code(totp_secret)
    
    # 3. Login to Zerodha
    session = requests.Session()
    response = session.post(
        "https://kite.zerodha.com/api/login",
        data={"user_id": user_id, "password": password}
    )
    
    # 4. Submit TOTP
    response = session.post(
        "https://kite.zerodha.com/api/twofa",
        data={"user_id": user_id, "twofa_value": totp_code}
    )
    
    # 5. Extract enctoken from cookies
    enctoken = session.cookies.get('enctoken')
    
    # 6. Save to database for reuse
    db.save_token(enctoken)
    
    return enctoken
```

#### File: `generate_totp.py`

```python
def generate_totp_code(secret):
    # Uses pyotp library
    totp = pyotp.TOTP(secret)
    code = totp.now()  # 6-digit code
    return code
```

#### Token Caching

```python
# In trader.py __init__
cached_token = db.get_valid_token()
if cached_token and _validate_token(cached_token):
    # Use cached token (skip login)
    enctoken = cached_token
else:
    # Login required
    enctoken = login_and_get_enctoken()
```

**Flow Diagram**:
```
User Input → Generate TOTP → Login API → 2FA API → Extract Token → Cache in DB
```

---

## 4. Data Fetching & Management

### Instrument Data Flow

#### File: `fetch_all_nifty_options.py`

```python
def fetch_instruments():
    # 1. Download from Zerodha
    url = "https://api.kite.trade/instruments"
    response = requests.get(url)
    
    # 2. Save all instruments
    with open('instruments.csv', 'w') as f:
        f.write(response.text)
    
    # 3. Filter NIFTY options
    df = pd.read_csv('instruments.csv')
    nifty_options = df[
        (df['name'] == 'NIFTY') & 
        (df['instrument_type'].isin(['CE', 'PE']))
    ]
    
    # 4. Save NIFTY options separately
    nifty_options.to_csv('all_nifty_options.csv')
```

#### File: `instruments.py`

```python
class InstrumentsManager:
    def __init__(self):
        # Load CSV into memory
        self.df = pd.read_csv('all_nifty_options.csv')
    
    def get_nifty_options(self):
        # Return all NIFTY options
        return self.df
    
    def search_symbol(self, symbol):
        # Find specific option
        return self.df[self.df['tradingsymbol'] == symbol]
```

**Data Structure**:
```
instruments.csv (9MB)
├── All instruments (stocks, indices, options, futures)
└── Filtered → all_nifty_options.csv (118KB)
    └── Only NIFTY CE/PE options
```

---

## 5. Django Integration

### How Django Connects to Core Files

#### Django Project Structure

```
Django Request Flow:
Browser → urls.py → views.py → Core Files → Database → Response
```

#### File: `grid_web/settings.py`

```python
# Django configuration
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    # ...
    'trading_app',  # Our app
]

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'paper_trading',
        # Uses same DB as database.py
    }
}
```

#### File: `grid_web/urls.py`

```python
# Main URL routing
urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('trading_app.urls')),  # Delegate to app
]
```

#### File: `trading_app/urls.py`

```python
# App-specific routing
urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('strategy/create/', views.strategy_create, name='strategy_create'),
    path('strategy/<int:pk>/start/', views.strategy_start, name='strategy_start'),
    # ... more routes
]
```

#### File: `trading_app/models.py`

```python
# Django ORM models (wraps database.py tables)
class Order(models.Model):
    order_id = models.AutoField(primary_key=True)
    symbol = models.CharField(max_length=20)
    # ... maps to 'orders' table in PostgreSQL
    
    class Meta:
        db_table = 'orders'  # Use existing table
        managed = False      # Don't let Django manage
```

**Key Point**: Django uses the SAME database tables that `database.py` creates!

---

## 6. Order Placement Flow

### How Orders Are Placed

#### File: `trader.py`

```python
class NiftyOptionsSeller:
    def __init__(self, emulation=True):
        self.emulation = emulation  # PAPER or REAL
        self.db = DatabaseManager()
        self.enctoken = # ... get token
    
    def sell_option(self, symbol, quantity, price):
        # Routes to paper or real
        return self._place_order(symbol, quantity, price, "SELL")
    
    def _place_order(self, symbol, quantity, price, transaction_type):
        if self.emulation:
            return self._place_paper_order(...)
        else:
            return self._place_real_order(...)
```

#### Paper Order Placement

```python
def _place_paper_order(self, symbol, quantity, price, transaction_type):
    # 1. Create order data
    order_data = {
        'symbol': 'NIFTY',
        'tradingsymbol': symbol,
        'transaction_type': transaction_type,
        'quantity': quantity,
        'price': price,
        'status': 'PENDING',
        'tag': f'PAPER_{transaction_type}'
    }
    
    # 2. Save to database ONLY (no API call)
    order_id = self.db.insert_order(order_data)
    
    # 3. Return order ID
    return order_id
```

#### Real Order Placement

```python
def _place_real_order(self, symbol, quantity, price, transaction_type):
    # 1. Call Zerodha API
    response = requests.post(
        "https://kite.zerodha.com/oms/orders/regular",
        data={
            'exchange': 'NFO',
            'tradingsymbol': symbol,
            'transaction_type': transaction_type,
            'quantity': quantity,
            'price': price,
            'order_type': 'LIMIT',
            'product': 'MIS',
            'validity': 'DAY'
        },
        headers={'Authorization': f'enctoken {self.enctoken}'}
    )
    
    # 2. Extract Zerodha order ID
    zerodha_order_id = response.json()['data']['order_id']
    
    # 3. Fetch actual status
    details = self.fetch_order_details(zerodha_order_id)
    
    # 4. Save to database with Zerodha order ID in tag
    order_data = {
        # ... same as paper
        'tag': f'REAL_{transaction_type}_{zerodha_order_id}',
        'status': details['status']  # PENDING/OPEN/COMPLETE
    }
    db_order_id = self.db.insert_order(order_data)
    
    # 5. Return Zerodha order ID
    return zerodha_order_id
```

---

## 7. Paper Trading System

### Complete Paper Trading Flow

#### File: `paper_trade_simulator.py`

```python
class PaperTradeSimulator:
    def __init__(self):
        self.running = False
        self.trader = NiftyOptionsSeller(emulation=True)
    
    def start_monitoring(self):
        # Start background thread
        thread = threading.Thread(target=self._monitor_loop)
        thread.start()
    
    def _monitor_loop(self):
        while self.running:
            # 1. Find PENDING paper orders
            orders = Order.objects.filter(
                tag__startswith='PAPER_',
                status='PENDING'
            )
            
            # 2. For each order
            for order in orders:
                # 3. Fetch current market price (LTP)
                ltp = self.trader.get_ltp(order.tradingsymbol)
                
                # 4. Check if order should fill
                should_fill = False
                if order.transaction_type == 'SELL':
                    should_fill = (ltp >= order.price)
                elif order.transaction_type == 'BUY':
                    should_fill = (ltp <= order.price)
                
                # 5. Fill order if conditions met
                if should_fill:
                    order.status = 'COMPLETE'
                    order.save()
                    logger.info(f"Order {order.order_id} filled at {ltp}")
            
            # 6. Wait 5 seconds
            time.sleep(5)
```

**Paper Trading Timeline**:
```
T+0s:  Order placed (status=PENDING)
T+5s:  Simulator checks LTP
T+10s: Simulator checks LTP again
T+15s: LTP reaches price → Order filled (status=COMPLETE)
T+20s: Monitor detects fill → Places replacement order
```

---

## 8. Real Trading System

### Complete Real Trading Flow

#### File: `real_trade_monitor.py`

```python
class RealTradeMonitor:
    def __init__(self):
        self.running = False
        self.trader = NiftyOptionsSeller(emulation=False)
    
    def _monitor_loop(self):
        while self.running:
            # 1. Find PENDING/OPEN real orders
            orders = Order.objects.filter(
                tag__startswith='REAL_',
                status__in=['PENDING', 'OPEN']
            )
            
            # 2. For each order
            for order in orders:
                # 3. Extract Zerodha order ID from tag
                # Tag format: REAL_SELL_123456
                zerodha_id = order.tag.split('_')[2]
                
                # 4. Fetch status from Zerodha API
                details = self.trader.fetch_order_details(zerodha_id)
                
                # 5. Update database if status changed
                if details['status'] != order.status:
                    order.status = details['status']
                    order.save()
                    logger.info(f"Order {order.order_id} → {details['status']}")
            
            # 6. Wait 10 seconds
            time.sleep(10)
```

**Real Trading Timeline**:
```
T+0s:   Order placed on Zerodha (status=PENDING)
T+10s:  Monitor checks Zerodha API
T+20s:  Monitor checks again
T+30s:  Market fills order on exchange
T+40s:  Monitor detects fill → Updates DB (status=COMPLETE)
T+45s:  Order Monitor detects fill → Places replacement order
```

---

## 9. Import Dependencies

### How Files Import Each Other

#### Dependency Graph

```
Django App (views.py)
    ↓ imports
trader.py
    ↓ imports
database.py
    ↓ imports
PostgreSQL

Django App (views.py)
    ↓ imports
instruments.py
    ↓ reads
all_nifty_options.csv

Django App (views.py)
    ↓ imports
paper_trade_simulator.py
    ↓ imports
trader.py → database.py

Django App (views.py)
    ↓ imports
real_trade_monitor.py
    ↓ imports
trader.py → database.py
```

#### File: `trading_app/views.py`

```python
# Django imports
from django.shortcuts import render, redirect
from .models import GridStrategy, Order

# Core file imports
from trader import NiftyOptionsSeller
from instruments import InstrumentsManager
from database import DatabaseManager
from paper_trade_simulator import start_paper_trade_simulator
from real_trade_monitor import start_real_trade_monitor

# Example usage in view
def strategy_start(request, pk):
    strategy = GridStrategy.objects.get(pk=pk)
    
    # Use core trader
    trader = NiftyOptionsSeller(emulation=(strategy.mode=='PAPER'))
    order_id = trader.sell_option(symbol, quantity, price)
    
    # Start appropriate monitor
    if strategy.mode == 'PAPER':
        start_paper_trade_simulator()
    else:
        start_real_trade_monitor()
```

#### Import Chain Example

```python
# views.py imports trader.py
from trader import NiftyOptionsSeller

# trader.py imports database.py
from database import DatabaseManager

# database.py imports psycopg2
import psycopg2

# Full chain:
views.py → trader.py → database.py → psycopg2 → PostgreSQL
```

---

## 10. Complete User Journey

### Scenario: User Creates and Runs a PAPER Strategy

#### Step 1: User Opens Web Interface

```
Browser → http://localhost:8000
    ↓
grid_web/urls.py routes to trading_app/urls.py
    ↓
trading_app/urls.py routes to views.dashboard
    ↓
views.dashboard renders dashboard.html
    ↓
User sees: Dashboard with "New Strategy" button
```

#### Step 2: User Creates Strategy

```
User clicks "New Strategy"
    ↓
Browser → /strategy/create/
    ↓
views.strategy_create (GET request)
    ↓
Renders strategy_form.html with empty form
    ↓
User fills form:
  - Symbol: NIFTY25D0226000CE
  - Grid Gap: 25
  - Grid Levels: 5
  - Quantity: 1 lot
  - Mode: PAPER
    ↓
User clicks "Create"
    ↓
Browser → /strategy/create/ (POST)
    ↓
views.strategy_create (POST request)
    ↓
1. Validate form
2. Convert lots to quantity (1 lot = 75 shares)
3. Fetch LTP using trader.get_ltp()
   ↓
   trader.py → Zerodha API → Returns LTP: 276.85
4. Calculate grid_base = round(276.85 / 25) * 25 = 275
5. Save to database:
   GridStrategy.objects.create(
       symbol='NIFTY25D0226000CE',
       grid_gap=25,
       grid_levels=5,
       quantity=75,
       mode='PAPER',
       ltp=276.85,
       grid_base=275,
       status='PENDING'
   )
6. Redirect to strategy detail page
```

#### Step 3: User Starts Strategy

```
User clicks "Start"
    ↓
Browser → /strategy/1/start/
    ↓
views.strategy_start(pk=1)
    ↓
1. Get strategy from database
2. Update status to 'ACTIVE'
3. Start grid placement thread:
   ↓
   def run_grid():
       trader = NiftyOptionsSeller(emulation=True)
       
       # Place 5 SELL orders
       for i in 1 to 5:
           price = 275 + (i * 25)  # 300, 325, 350, 375, 400
           order_id = trader.sell_option(
               'NIFTY25D0226000CE',
               75,
               price
           )
           # Tag order with strategy ID
           Order.objects.filter(order_id=order_id).update(
               tag='STRATEGY_1'
           )
   
4. Start order monitoring thread:
   ↓
   def _monitor_strategy_orders(strategy_id=1):
       while True:
           # Find COMPLETE orders
           filled = Order.objects.filter(
               tag='STRATEGY_1',
               status='COMPLETE'
           )
           
           # Place replacement orders
           for order in filled:
               if order.transaction_type == 'SELL':
                   buy_price = order.price - 25
                   trader.buy_option(..., buy_price)
               elif order.transaction_type == 'BUY':
                   sell_price = order.price + 25
                   trader.sell_option(..., sell_price)
           
           time.sleep(5)

5. Start Paper Trade Simulator:
   ↓
   start_paper_trade_simulator()
   
6. Redirect to monitor page
```

#### Step 4: Automatic Trading Begins

```
Paper Trade Simulator (every 5 seconds):
    ↓
1. Find PENDING paper orders
2. Fetch LTP for each order
3. Check if LTP >= order price (for SELL)
4. If yes, mark order as COMPLETE

Order Monitor (every 5 seconds):
    ↓
1. Find COMPLETE orders
2. Calculate replacement price
3. Place opposite order
4. Tag with strategy ID

Example Timeline:
T+0s:   5 SELL orders placed at 300, 325, 350, 375, 400
T+5s:   Simulator checks LTP = 295 (no fills)
T+10s:  Simulator checks LTP = 305 (order at 300 fills!)
T+15s:  Monitor detects fill → Places BUY at 275
T+20s:  Simulator checks LTP = 270 (BUY at 275 fills!)
T+25s:  Monitor detects fill → Places SELL at 300
T+30s:  Grid continues infinitely...
```

#### Step 5: User Monitors Progress

```
User views Dashboard
    ↓
views.dashboard queries:
  - Total orders: Order.objects.count()
  - Active strategies: GridStrategy.objects.filter(status='ACTIVE')
  - Completed orders: Order.objects.filter(status='COMPLETE')
    ↓
Renders dashboard with stats

User views Strategy Detail
    ↓
views.strategy_detail(pk=1)
    ↓
Queries:
  - Strategy: GridStrategy.objects.get(pk=1)
  - Orders: Order.objects.filter(tag='STRATEGY_1')
    ↓
Renders strategy_detail.html with order list
```

---

## Complete Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                         USER BROWSER                        │
└────────────────────────┬────────────────────────────────────┘
                         │ HTTP Request
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                      DJANGO FRAMEWORK                       │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  grid_web/urls.py → trading_app/urls.py → views.py  │  │
│  └──────────────────────┬───────────────────────────────┘  │
│                         │                                   │
│  ┌──────────────────────┴───────────────────────────────┐  │
│  │              trading_app/models.py                   │  │
│  │  (GridStrategy, Order - Django ORM)                  │  │
│  └──────────────────────┬───────────────────────────────┘  │
└─────────────────────────┼───────────────────────────────────┘
                          │
        ┌─────────────────┼─────────────────┐
        │                 │                 │
        ↓                 ↓                 ↓
┌───────────────┐  ┌──────────────┐  ┌──────────────┐
│   trader.py   │  │instruments.py│  │ database.py  │
│               │  │              │  │              │
│ - sell_option │  │ - get_nifty  │  │ - insert_    │
│ - buy_option  │  │   _options() │  │   order()    │
│ - get_ltp()   │  │              │  │ - get_orders │
└───────┬───────┘  └──────┬───────┘  └──────┬───────┘
        │                 │                  │
        │                 │                  ↓
        │                 │          ┌──────────────┐
        │                 │          │  PostgreSQL  │
        │                 │          │   Database   │
        │                 │          └──────────────┘
        │                 │
        │                 ↓
        │         ┌──────────────────┐
        │         │ all_nifty_       │
        │         │ options.csv      │
        │         └──────────────────┘
        │
        ↓
┌─────────────────────────────────────┐
│       Zerodha Kite API              │
│  - Login/Authentication             │
│  - Place Orders                     │
│  - Fetch LTP                        │
│  - Get Order Status                 │
└─────────────────────────────────────┘

Background Threads:
┌──────────────────────────┐  ┌──────────────────────────┐
│ paper_trade_simulator.py │  │  real_trade_monitor.py   │
│ - Auto-fill PAPER orders │  │ - Sync REAL order status │
│ - Check LTP every 5s     │  │ - Poll Zerodha every 10s │
└──────────────────────────┘  └──────────────────────────┘
            │                              │
            └──────────┬───────────────────┘
                       ↓
            ┌──────────────────────┐
            │ _monitor_strategy_   │
            │ orders() in views.py │
            │ - Detect fills       │
            │ - Place replacements │
            └──────────────────────┘
```

---

## Summary: How Everything Works Together

1. **User interacts** with Django web interface
2. **Django views** call core Python files (trader.py, instruments.py)
3. **Core files** interact with Zerodha API and PostgreSQL
4. **Background threads** run continuously:
   - Paper Trade Simulator (auto-fills orders)
   - Real Trade Monitor (syncs status)
   - Order Monitor (places replacements)
5. **Database** stores everything (strategies, orders)
6. **Django ORM** provides web interface to database data

**Key Insight**: Django is just the web interface layer. The core trading logic lives in standalone Python files that can work independently!

