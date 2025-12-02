#!/usr/bin/env python3
"""
NIFTY Options Trader - SELL Only
Supports both Paper Trading (emulation=True) and Real Trading (emulation=False)
"""

from database import DatabaseManager
from kites_login import login_and_get_enctoken
import requests


class NiftyOptionsSeller:
    """
    NIFTY Options Trading - SELL Orders Only
    
    emulation=True  -> Paper Trading (Simulated, saved to DB only)
    emulation=False -> Real Trading (Live orders on Zerodha)
    """
    
    def __init__(self, enctoken=None, emulation=True):
        """
        Initialize trader
        
        Args:
            enctoken: Zerodha enctoken (auto-login if None)
            emulation: True for paper trading, False for real trading
        """
        self.emulation = emulation
        self.db = DatabaseManager()
        
        # Try to get cached token if none provided
        if enctoken is None:
            print("Checking for cached session...")
            cached_token = self.db.get_valid_token()
            
            if cached_token:
                print("Found cached token. Validating...")
                if self._validate_token(cached_token):
                    print("Token is valid. Skipping login.")
                    enctoken = cached_token
                else:
                    print("Cached token expired/invalid.")
            
        # Login if still no valid token
        if enctoken is None:
            print("Logging in to Zerodha...")
            enctoken = login_and_get_enctoken()
            # Save new token to DB
            self.db.save_token(enctoken)
            print("New session cached.")
        
        self.enctoken = enctoken
        self.base_url = "https://kite.zerodha.com"
        self.headers = {
            'Authorization': f'enctoken {enctoken}',
            'User-Agent': 'Mozilla/5.0',
            'Referer': 'https://kite.zerodha.com/dashboard',
            'X-Kite-Version': '3'
        }
        
        # Display mode
        mode = "PAPER TRADING (Simulated)" if emulation else "REAL TRADING (Live)"
        print(f"\n{'='*60}")
        print(f"  NIFTY Options Seller - {mode}")
        print(f"  Transaction Type: SELL ONLY")
        print(f"{'='*60}\n")

    def _validate_token(self, enctoken):
        """Check if token is valid by making a lightweight API call"""
        try:
            headers = {
                'Authorization': f'enctoken {enctoken}',
                'User-Agent': 'Mozilla/5.0'
            }
            # Fetch profile or orders to validate session
            response = requests.get("https://kite.zerodha.com/oms/orders", headers=headers)
            
            if response.status_code == 200:
                return True
            else:
                print(f"[DEBUG] Token validation failed. Status: {response.status_code}, Response: {response.text[:100]}")
                return False
        except Exception as e:
            print(f"[DEBUG] Token validation error: {e}")
            return False
            
    def get_ltp(self, symbol):
        """
        Get Last Traded Price (LTP) for a symbol or instrument token
        
        Args:
            symbol: Trading symbol (str) OR Instrument Token (int)
            
        Returns:
            float: LTP or None if failed
        """
        try:
            # Check if input is instrument token (int) or symbol (str)
            is_token = isinstance(symbol, int) or (isinstance(symbol, str) and symbol.isdigit())
            
            # For symbols, use Basket Margin method directly (avoids blocked /quote endpoint)
            if not is_token:
                return self._fetch_ltp_via_margin(symbol)
            
            # For tokens, try standard API (may still work for some session types)
            url = f"{self.base_url}/oms/quote/ltp"
            params = {'i': str(symbol)}
            key = str(symbol)
            
            response = requests.get(url, headers=self.headers, params=params)
            
            if response.status_code == 200:
                data = response.json().get('data', {})
                if key in data:
                    return data[key]['last_price']
            
            print(f"[WARN] Could not fetch LTP for token {symbol}. Status: {response.status_code}")
            return None
            
        except Exception as e:
            print(f"[ERROR] Error fetching LTP: {e}")
            return None

    def _fetch_ltp_via_margin(self, symbol):
        """
        Fallback method to fetch LTP using Basket Margin endpoint.
        Simulates a BUY order to get the option premium (which equals Price * Qty).
        """
        try:
            url = f"{self.base_url}/oms/margins/basket"
            
            # Determine exchange (default to NFO for options, NSE for others)
            # This is a heuristic. Ideally we should know the exchange.
            exchange = "NFO" 
            if "NIFTY" in symbol and not any(x in symbol for x in ["CE", "PE"]):
                 exchange = "NSE" # Index
            elif ":" in symbol:
                parts = symbol.split(":")
                exchange = parts[0]
                symbol = parts[1]
            
            data = [
                {
                    "exchange": exchange,
                    "tradingsymbol": symbol,
                    "transaction_type": "BUY",
                    "variety": "regular",
                    "product": "NRML",
                    "order_type": "MARKET",
                    "quantity": 1 # Use 1 to get exact price (Premium = Price * 1)
                }
            ]
            
            response = requests.post(url, headers=self.headers, json=data)
            
            if response.status_code == 200:
                res_json = response.json()
                # Extract total margin which equals option premium for BUY orders
                if 'data' in res_json and 'initial' in res_json['data']:
                    ltp = res_json['data']['initial']['total']
                    print(f"[SUCCESS] Fetched LTP via fallback: {ltp}")
                    return ltp
                elif 'data' in res_json and 'orders' in res_json['data']:
                     # Sometimes response structure might be different
                     ltp = res_json['data']['orders'][0]['total']
                     print(f"[SUCCESS] Fetched LTP via fallback (orders): {ltp}")
                     return ltp
            
            print(f"[WARN] Fallback LTP failed. Status: {response.status_code}, Resp: {response.text[:100]}")
            return None
            
        except Exception as e:
            print(f"[ERROR] Error in fallback LTP: {e}")
            return None
    
    def buy_option(self, symbol, quantity, price, product="MIS"):
        """
        Place a BUY limit order for NIFTY option
        """
        return self._place_order(symbol, quantity, price, "BUY", product)

    def sell_option(self, symbol, quantity, price, product="MIS"):
        """
        Place a SELL limit order for NIFTY option
        """
        return self._place_order(symbol, quantity, price, "SELL", product)

    def _place_order(self, symbol, quantity, price, transaction_type, product="MIS"):
        """
        Internal method to place order (BUY or SELL)
        """
        # Validate
        if quantity <= 0:
            raise ValueError("Quantity must be positive")
        if quantity % 75 != 0:
            raise ValueError("Quantity must be multiple of 75 (NIFTY lot size)")
        if price <= 0:
            raise ValueError("Price must be positive")
        
        # Route to paper or real trading
        if self.emulation:
            return self._place_paper_order(symbol, quantity, price, transaction_type, product)
        else:
            return self._place_real_order(symbol, quantity, price, transaction_type, product)
    
    def _place_paper_order(self, symbol, quantity, price, transaction_type, product):
        """Paper trading - save to database only"""
        order_data = {
            'symbol': 'NIFTY',
            'exchange': 'NFO',
            'tradingsymbol': symbol,
            'transaction_type': transaction_type,
            'order_type': 'LIMIT',
            'quantity': quantity,
            'price': price,
            'trigger_price': None,
            'product': product,
            'validity': 'DAY',
            'tag': f'PAPER_{transaction_type}',
            'status': 'PENDING',
            'status_message': None
        }
        
        order_id = self.db.insert_order(order_data)
        
        print(f"""
{'='*60}
  PAPER TRADE - {transaction_type} ORDER PLACED (Simulated)
{'='*60}
  Order ID    : #{order_id}
  Symbol      : {symbol}
  Type        : {transaction_type}
  Quantity    : {quantity} ({quantity//75} lots)
  Limit Price : Rs.{price}
  Product     : {product}
  Status      : SAVED TO DATABASE
{'='*60}
        """)
        
        return order_id
    
    def fetch_order_details(self, order_id):
        """Fetch current status of an order from Zerodha"""
        try:
            url = f"{self.base_url}/oms/orders/{order_id}"
            response = requests.get(url, headers=self.headers)
            
            if response.status_code == 200:
                data = response.json().get('data', [])
                # The API returns a list of order history, last one is current state
                if data:
                    latest = data[-1]
                    return {
                        'status': latest.get('status'),
                        'status_message': latest.get('status_message'),
                        'order_id': latest.get('order_id')
                    }
            return None
        except Exception as e:
            print(f"[WARN] Could not fetch order details: {e}")
            return None
    
    def fetch_all_orders(self):
        """
        Fetch all orders from Zerodha (more efficient than fetching individually)
        
        Returns:
            dict: {order_id: order_details} mapping
        """
        try:
            url = f"{self.base_url}/oms/orders"
            response = requests.get(url, headers=self.headers)
            
            if response.status_code == 200:
                orders = response.json().get('data', [])
                # Create a mapping of order_id to order details
                order_map = {}
                for order in orders:
                    order_id = order.get('order_id')
                    if order_id:
                        order_map[order_id] = {
                            'status': order.get('status'),
                            'status_message': order.get('status_message'),
                            'order_id': order_id,
                            'tradingsymbol': order.get('tradingsymbol'),
                            'transaction_type': order.get('transaction_type'),
                            'quantity': order.get('quantity'),
                            'price': order.get('price')
                        }
                return order_map
            
            print(f"[WARN] Could not fetch orders. Status: {response.status_code}")
            return {}
            
        except Exception as e:
            print(f"[ERROR] Error fetching all orders: {e}")
            return {}


    def _place_real_order(self, symbol, quantity, price, transaction_type, product):
        """Real trading - place actual order on Zerodha"""
        try:
            url = f"{self.base_url}/oms/orders/regular"
            
            payload = {
                'exchange': 'NFO',
                'tradingsymbol': symbol,
                'transaction_type': transaction_type,
                'order_type': 'LIMIT',
                'quantity': str(quantity),
                'price': str(price),
                'product': product,
                'validity': 'DAY'
            }
            
            print(f"\n[DEBUG] Placing REAL {transaction_type} order...")
            
            response = requests.post(url, data=payload, headers=self.headers)
            
            if response.status_code != 200:
                raise Exception(f"API Error {response.status_code}: {response.text}")
            
            result = response.json()
            
            if result.get('status') == 'success':
                order_id = result['data']['order_id']
                print(f"[DEBUG] Order sent. ID: {order_id}")
                
                # Wait briefly for exchange to process
                import time
                time.sleep(0.5)
                
                # Fetch ACTUAL status
                real_status = 'PENDING'
                status_message = None
                
                details = self.fetch_order_details(order_id)
                if details:
                    real_status = details['status']
                    status_message = details['status_message']
                    print(f"[DEBUG] Actual Status: {real_status}")
                    if status_message:
                        print(f"[DEBUG] Message: {status_message}")
                
                # Save to database with ACTUAL status
                order_data = {
                    'symbol': 'NIFTY',
                    'exchange': 'NFO',
                    'tradingsymbol': symbol,
                    'transaction_type': transaction_type,
                    'order_type': 'LIMIT',
                    'quantity': quantity,
                    'price': price,
                    'trigger_price': None,
                    'product': product,
                    'validity': 'DAY',
                    'tag': f'REAL_{transaction_type}_{order_id}',
                    'status': real_status,
                    'status_message': status_message
                }
                self.db.insert_order(order_data)
                
                print(f"""
{'='*60}
  REAL ORDER PLACED ON ZERODHA (LIVE)
{'='*60}
  Order ID    : {order_id}
  Symbol      : {symbol}
  Type        : {transaction_type}
  Quantity    : {quantity} ({quantity//75} lots)
  Limit Price : Rs.{price}
  Status      : {real_status}
""")
                if status_message:
                    print(f"  Reason      : {status_message}")
                print(f"{'='*60}")
                
                return order_id
            else:
                raise Exception(f"Order failed: {result}")
                
        except Exception as e:
            print(f"\n[ERROR] Real order placement failed: {e}")
            print(f"[INFO] Falling back to paper trade...")
            # Fallback to paper trade on error
            return self._place_paper_order(symbol, quantity, price, transaction_type, product)

    def cancel_all_orders(self):
        """
        Cancel all open orders
        """
        print("Cancelling all open orders...")
        # In a real scenario, we would fetch open orders from Zerodha and cancel them.
        # For paper trading, we just update DB status.
        
        if self.emulation:
            # Update all PENDING orders in DB to CANCELLED
            with self.db.conn.cursor() as cur:
                cur.execute("UPDATE orders SET status = 'CANCELLED' WHERE status = 'PENDING'")
            print("All paper orders cancelled.")
        else:
            # Real trading: Fetch open orders and cancel
            try:
                url = f"{self.base_url}/oms/orders"
                response = requests.get(url, headers=self.headers)
                if response.status_code == 200:
                    orders = response.json().get('data', [])
                    for order in orders:
                        if order['status'] in ['OPEN', 'PENDING', 'TRIGGER PENDING']:
                            order_id = order['order_id']
                            print(f"Cancelling real order {order_id}...")
                            # Cancel API call
                            cancel_url = f"{self.base_url}/oms/orders/regular/{order_id}"
                            requests.delete(cancel_url, headers=self.headers)
            except Exception as e:
                print(f"Error cancelling orders: {e}")
    
    def get_orders(self, limit=10):
        """View recent orders from database"""
        orders = self.db.get_orders()
        
        if not orders:
            print("\nNo orders found in database.")
            return []
        
        print(f"\n{'='*80}")
        print(f"ORDER BOOK - Recent {limit} Orders")
        print(f"{'='*80}")
        print(f"{'ID':>4} | {'Symbol':^20} | {'Type':^4} | {'Qty':>5} | {'Price':>8} | {'Status':^10}")
        print("-" * 80)
        
        for order in orders[:limit]:
            print(f"{order['order_id']:>4} | {order['tradingsymbol']:^20} | {order['transaction_type']:^4} | {order['quantity']:>5} | Rs.{order['price']:>6} | {order['status']:^10}")
        
        print("=" * 80 + "\n")
        
        return orders


if __name__ == "__main__":
    # Example usage
    print("\n" + "="*60)
    print("EXAMPLE: NIFTY OPTIONS SELL")
    print("="*60)
    
    # Setup database
    print("\nSetting up database...")
    db = DatabaseManager()
    db.create_tables()
    db.close()
    
  
    seller = NiftyOptionsSeller(emulation=False)
    
    # Sell a NIFTY PUT option (from our CSV)
    seller.sell_option(
        symbol="NIFTY25D0225200PE",  # Dec 2, 2025, Strike 25200, PUT
        quantity=75,                  # 1 lot (NIFTY lot size = 75)
        price=20.00,                  # Limit price (within circuit limit)
        product="MIS"                 # Intraday
    )
    
    # View orders
    seller.get_orders(limit=5)
    
   
