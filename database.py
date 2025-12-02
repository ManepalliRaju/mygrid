#!/usr/bin/env python3
"""
Database Manager for NIFTY Options Trading
Manages order storage in PostgreSQL
"""

import psycopg2
from psycopg2.extras import RealDictCursor
import os
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()


class DatabaseManager:
    """Manages database operations for trading orders"""
    
    def __init__(self):
        """Initialize database connection"""
        self.conn = psycopg2.connect(
            host=os.getenv('DB_HOST', 'localhost'),
            port=os.getenv('DB_PORT', '5432'),
            database=os.getenv('DB_NAME', 'paper_trading'),
            user=os.getenv('DB_USER', 'postgres'),
            password=os.getenv('DB_PASSWORD')
        )
        self.conn.autocommit = True
    
    def create_tables(self):
        """Create orders and tokens tables if not exists"""
        with self.conn.cursor() as cur:
            # Orders table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    order_id SERIAL PRIMARY KEY,
                    symbol VARCHAR(20),
                    exchange VARCHAR(10),
                    tradingsymbol VARCHAR(50),
                    transaction_type VARCHAR(10),
                    order_type VARCHAR(20),
                    quantity INTEGER,
                    price DECIMAL(10, 2),
                    trigger_price DECIMAL(10, 2),
                    product VARCHAR(10),
                    validity VARCHAR(10),
                    status VARCHAR(20) DEFAULT 'PENDING',
                    tag VARCHAR(50),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Tokens table for caching login sessions
            cur.execute("""
                CREATE TABLE IF NOT EXISTS tokens (
                    token_id SERIAL PRIMARY KEY,
                    enctoken TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Add status_message column if it doesn't exist (migration)
            try:
                cur.execute("ALTER TABLE orders ADD COLUMN status_message TEXT")
            except psycopg2.errors.DuplicateColumn:
                pass  # Column already exists
                
            print("[OK] Database tables ready")
            
    def save_token(self, enctoken):
        """Save enctoken to database"""
        with self.conn.cursor() as cur:
            cur.execute("INSERT INTO tokens (enctoken) VALUES (%s)", (enctoken,))
            
    def get_valid_token(self):
        """Get most recent token"""
        with self.conn.cursor() as cur:
            cur.execute("SELECT enctoken FROM tokens ORDER BY created_at DESC LIMIT 1")
            result = cur.fetchone()
            return result[0] if result else None

    def insert_order(self, order_data):
        """
        Insert order into database
        
        Args:
            order_data: dict with order details
        
        Returns:
            order_id
        """
        # Ensure status_message is present
        if 'status_message' not in order_data:
            order_data['status_message'] = None
            
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO orders (
                    symbol, exchange, tradingsymbol, transaction_type,
                    order_type, quantity, price, trigger_price,
                    product, validity, tag, status, status_message
                ) VALUES (
                    %(symbol)s, %(exchange)s, %(tradingsymbol)s, %(transaction_type)s,
                    %(order_type)s, %(quantity)s, %(price)s, %(trigger_price)s,
                    %(product)s, %(validity)s, %(tag)s, %(status)s, %(status_message)s
                )
                RETURNING order_id
            """, order_data)
            
            order_id = cur.fetchone()[0]
            return order_id
    
    def get_orders(self, limit=100):
        """Get recent orders from database"""
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT * FROM orders
                ORDER BY created_at DESC
                LIMIT %s
            """, (limit,))
            
            return cur.fetchall()
    
    def get_order_by_id(self, order_id):
        """Get specific order by ID"""
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT * FROM orders
                WHERE order_id = %s
            """, (order_id,))
            
            return cur.fetchone()
    
    def update_order_status(self, order_id, status):
        """Update order status"""
        with self.conn.cursor() as cur:
            cur.execute("""
                UPDATE orders
                SET status = %s, updated_at = CURRENT_TIMESTAMP
                WHERE order_id = %s
            """, (status, order_id))
    
    def delete_order(self, order_id):
        """Delete order from database"""
        with self.conn.cursor() as cur:
            cur.execute("DELETE FROM orders WHERE order_id = %s", (order_id,))
    
    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()


if __name__ == "__main__":
    # Test database connection and setup
    print("Testing database connection...")
    
    try:
        db = DatabaseManager()
        db.create_tables()
        
        # Test insert
        test_order = {
            'symbol': 'NIFTY',
            'exchange': 'NFO',
            'tradingsymbol': 'TEST_SYMBOL',
            'transaction_type': 'SELL',
            'order_type': 'LIMIT',
            'quantity': 75,
            'price': 100.00,
            'trigger_price': None,
            'product': 'MIS',
            'validity': 'DAY',
            'tag': 'TEST'
        }
        
        order_id = db.insert_order(test_order)
        print(f"[OK] Test order inserted: ID {order_id}")
        
        # Test retrieve
        orders = db.get_orders(limit=5)
        print(f"[OK] Retrieved {len(orders)} orders")
        
        # Clean up test order
        db.delete_order(order_id)
        print(f"[OK] Test order deleted")
        
        db.close()
        print("\n[SUCCESS] Database is working correctly!")
        
    except Exception as e:
        print(f"\n[ERROR] Database test failed: {e}")
        print("\nMake sure:")
        print("1. PostgreSQL is running")
        print("2. Database 'paper_trading' exists")
        print("3. Credentials in .env are correct")
