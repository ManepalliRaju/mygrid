#!/usr/bin/env python3
"""
Paper Trade Simulator - Automatic Order Fill Simulation
Monitors PENDING paper orders and auto-fills them when market prices reach limit prices.
"""

import threading
import time
import logging
from decimal import Decimal
from datetime import datetime

# Django ORM imports (works when Django is initialized)
from trading_app.models import Order, GridStrategy
from trader import NiftyOptionsSeller
from database import DatabaseManager

# Initialize logger
logger = logging.getLogger('trading_app')


class PaperTradeSimulator:
    """
    Background service to simulate realistic order fills for paper trading.
    
    Monitors PENDING orders and auto-fills them when market prices meet conditions:
    - SELL orders: Fill when LTP >= limit_price
    - BUY orders: Fill when LTP <= limit_price
    """
    
    def __init__(self, check_interval=5):
        """
        Initialize simulator
        
        Args:
            check_interval: Seconds between price checks (default: 5)
        """
        self.check_interval = check_interval
        self.running = False
        self.monitor_thread = None
        self.trader = None  # Will be initialized in thread
        
        logger.info("=" * 60)
        logger.info("Paper Trade Simulator Initialized")
        logger.info(f"  Check Interval: {check_interval} seconds")
        logger.info("=" * 60)
    
    def start_monitoring(self):
        """Start background monitoring thread"""
        if self.running:
            logger.warning("[PaperSim] Simulator already running")
            return
        
        self.running = True
        self.monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True,
            name="PaperTradeSimulator"
        )
        self.monitor_thread.start()
        logger.info("[PaperSim] ✓ Background monitoring started")
    
    def stop_monitoring(self):
        """Stop background monitoring"""
        if not self.running:
            return
        
        logger.info("[PaperSim] Stopping simulator...")
        self.running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=10)
        logger.info("[PaperSim] ✓ Simulator stopped")
    
    def _monitor_loop(self):
        """Main monitoring loop - runs in background thread"""
        logger.info("[PaperSim] ════════════════════════════════════════")
        logger.info("[PaperSim] PAPER TRADE SIMULATOR ACTIVE")
        logger.info("[PaperSim] ════════════════════════════════════════")
        
        # Initialize trader in thread context
        self.trader = NiftyOptionsSeller(emulation=True)
        
        consecutive_errors = 0
        max_consecutive_errors = 5
        
        while self.running:
            try:
                # Check if there are any active paper strategies
                active_paper_strategies = GridStrategy.objects.filter(
                    mode='PAPER',
                    status='ACTIVE'
                ).count()
                
                if active_paper_strategies == 0:
                    logger.info("[PaperSim] No active paper strategies. Pausing checks...")
                    time.sleep(self.check_interval * 2)  # Wait longer when idle
                    continue
                
                # Check and fill orders
                filled_count = self._check_and_fill_orders()
                
                if filled_count > 0:
                    logger.info(f"[PaperSim] Filled {filled_count} order(s)")
                
                # Reset error counter on success
                consecutive_errors = 0
                
                # Wait before next check
                time.sleep(self.check_interval)
                
            except Exception as e:
                consecutive_errors += 1
                logger.error(f"[PaperSim] Error in monitoring loop (attempt {consecutive_errors}/{max_consecutive_errors}): {e}")
                
                if consecutive_errors >= max_consecutive_errors:
                    logger.error(f"[PaperSim] Too many consecutive errors. Stopping simulator.")
                    self.running = False
                    break
                
                # Wait before retry
                time.sleep(self.check_interval)
        
        logger.info("[PaperSim] ════════════════════════════════════════")
        logger.info("[PaperSim] MONITORING LOOP ENDED")
        logger.info("[PaperSim] ════════════════════════════════════════")
    
    def _check_and_fill_orders(self):
        """
        Check all PENDING paper orders and fill if conditions are met
        
        Returns:
            Number of orders filled
        """
        # Get all active PAPER mode strategies
        paper_strategies = GridStrategy.objects.filter(
            mode='PAPER',
            status='ACTIVE'
        )
        
        if not paper_strategies.exists():
            return 0
        
        # Get all PENDING orders from PAPER mode strategies
        strategy_ids = [s.pk for s in paper_strategies]
        pending_orders = Order.objects.filter(
            status='PENDING'
        )
        
        # Filter orders that belong to paper strategies (tag contains STRATEGY_{id})
        paper_orders = []
        for order in pending_orders:
            if order.tag:
                for sid in strategy_ids:
                    if f'STRATEGY_{sid}' in order.tag:
                        paper_orders.append(order)
                        break
        
        if not paper_orders:
            return 0
        
        # Check pending orders silently
        
        filled_count = 0
        
        # Group orders by symbol to minimize API calls
        symbols_to_check = {}
        for order in paper_orders:
            symbol = order.tradingsymbol
            if symbol not in symbols_to_check:
                symbols_to_check[symbol] = []
            symbols_to_check[symbol].append(order)
        
        # Check each symbol's LTP and fill matching orders
        for symbol, orders in symbols_to_check.items():
            try:
                # Fetch current LTP
                ltp = self.trader.get_ltp(symbol)
                
                if ltp is None:
                    logger.warning(f"[PaperSim] Could not fetch LTP for {symbol}, skipping...")
                    continue
                
                # LTP fetched successfully - UPDATE STRATEGY LTP IN DB
                try:
                    # Find strategies using this symbol and update their LTP
                    # This enables live LTP on dashboard
                    strategies_to_update = GridStrategy.objects.filter(
                        symbol=symbol,
                        status='ACTIVE',
                        mode='PAPER'
                    )
                    for strategy in strategies_to_update:
                        strategy.ltp = Decimal(str(ltp))
                        strategy.save(update_fields=['ltp'])
                except Exception as e:
                    logger.error(f"[PaperSim] Failed to update LTP for strategy: {e}")
                
                # Check each order for this symbol
                for order in orders:
                    limit_price = float(order.price)
                    
                    # Determine if order should be filled
                    should_fill = False
                    
                    if order.transaction_type == 'SELL':
                        # SELL order fills when market rises to/above limit price
                        if ltp >= limit_price:
                            should_fill = True
                    
                    elif order.transaction_type == 'BUY':
                        # BUY order fills when market drops to/below limit price
                        if ltp <= limit_price:
                            should_fill = True
                    
                    if should_fill:
                        self._fill_order(order, ltp)
                        filled_count += 1
                
            except Exception as e:
                logger.error(f"[PaperSim] Error checking symbol {symbol}: {e}")
                continue
        
        return filled_count
    
    def _fill_order(self, order, fill_price):
        """
        Mark order as filled
        
        Args:
            order: Order object to fill
            fill_price: Price at which order was filled
        """
        try:
            logger.info(f"[PaperSim] ═══════════════════════════════════════════")
            logger.info(f"[PaperSim] ✓✓✓ AUTO-FILLING PAPER ORDER ✓✓✓")
            logger.info(f"[PaperSim]   Order ID: #{order.order_id}")
            logger.info(f"[PaperSim]   Symbol: {order.tradingsymbol}")
            logger.info(f"[PaperSim]   Type: {order.transaction_type}")
            logger.info(f"[PaperSim]   Limit Price: {order.price}")
            logger.info(f"[PaperSim]   Fill Price: {fill_price}")
            logger.info(f"[PaperSim]   Quantity: {order.quantity} ({order.quantity // 75} lots)")
            
            # Update order status to COMPLETE
            order.status = 'COMPLETE'
            order.save()
            
            logger.info(f"[PaperSim]   Status: PENDING → COMPLETE")
            logger.info(f"[PaperSim] ═══════════════════════════════════════════")
            
        except Exception as e:
            logger.error(f"[PaperSim] Error filling order {order.order_id}: {e}")


# Global simulator instance
_simulator_instance = None


def get_simulator():
    """Get or create global simulator instance"""
    global _simulator_instance
    if _simulator_instance is None:
        _simulator_instance = PaperTradeSimulator(check_interval=5)
    return _simulator_instance


def start_paper_trade_simulator():
    """Start the global paper trade simulator"""
    simulator = get_simulator()
    simulator.start_monitoring()
    return simulator


def stop_paper_trade_simulator():
    """Stop the global paper trade simulator"""
    global _simulator_instance
    if _simulator_instance:
        _simulator_instance.stop_monitoring()


if __name__ == "__main__":
    # Test mode - requires Django to be initialized
    print("Paper Trade Simulator - Test Mode")
    print("=" * 60)
    print("This module requires Django to be running.")
    print("Start it via: python manage.py runserver")
    print("=" * 60)
