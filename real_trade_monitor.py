#!/usr/bin/env python3
"""
Real Trade Monitor - Automatic Order Status Synchronization
Monitors REAL orders on Zerodha and syncs status to database for automatic grid trading.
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


class RealTradeMonitor:
    """
    Background service to monitor REAL orders on Zerodha and sync status to database.
    
    This enables automatic grid trading for REAL mode by:
    1. Polling Zerodha API for order status updates
    2. Updating database when orders are filled
    3. Allowing existing monitoring logic to place replacement orders
    
    Similar to PaperTradeSimulator but for real orders.
    """
    
    def __init__(self, check_interval=10):
        """
        Initialize monitor
        
        Args:
            check_interval: Seconds between status checks (default: 10)
                           Longer than paper mode to respect API rate limits
        """
        self.check_interval = check_interval
        self.running = False
        self.thread = None
        self.trader = None
        
        logger.info("=" * 60)
        logger.info("Real Trade Monitor Initialized")
        logger.info(f"  Check Interval: {check_interval} seconds")
        logger.info("=" * 60)
    
    def start_monitoring(self):
        """Start background monitoring thread"""
        if self.running:
            logger.warning("[RealMonitor] Already running")
            return
        
        self.running = True
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()
        logger.info("[RealMonitor] REAL TRADE MONITOR ACTIVE")
    
    def stop_monitoring(self):
        """Stop background monitoring"""
        if not self.running:
            return
        
        logger.info("[RealMonitor] Stopping monitor...")
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info("[RealMonitor] Monitor stopped")
    
    def _monitor_loop(self):
        """Main monitoring loop - runs in background thread"""
        logger.info("[RealMonitor] Monitor loop started")
        
        while self.running:
            try:
                # Check if there are any ACTIVE REAL strategies
                active_real_strategies = GridStrategy.objects.filter(
                    status='ACTIVE',
                    mode='REAL'
                ).count()
                
                if active_real_strategies == 0:
                    logger.info("[RealMonitor] No active REAL strategies. Pausing checks...")
                    time.sleep(self.check_interval)
                    continue
                
                # Sync order statuses
                synced_count = self._sync_order_statuses()
                
                if synced_count > 0:
                    logger.info(f"[RealMonitor] Synced {synced_count} order(s)")
                
                # FETCH AND SAVE LIVE LTP FOR ACTIVE STRATEGIES
                # This enables live LTP display on dashboard
                try:
                    # Get unique symbols from active REAL strategies
                    strategies = GridStrategy.objects.filter(status='ACTIVE', mode='REAL')
                    symbols = set(s.symbol for s in strategies)
                    
                    if symbols:
                        # Initialize trader if needed
                        if not self.trader:
                            self.trader = NiftyOptionsSeller(emulation=False)
                            
                        for symbol in symbols:
                            ltp = self.trader.get_ltp(symbol)
                            if ltp:
                                # Update all strategies with this symbol
                                GridStrategy.objects.filter(
                                    symbol=symbol, 
                                    status='ACTIVE', 
                                    mode='REAL'
                                ).update(ltp=Decimal(str(ltp)))
                                # logger.debug(f"[RealMonitor] Updated LTP for {symbol}: {ltp}")
                except Exception as e:
                    logger.error(f"[RealMonitor] Error updating LTP: {e}")
                
            except Exception as e:
                logger.error(f"[RealMonitor] Error in monitor loop: {e}")
            
            # Wait before next check
            time.sleep(self.check_interval)
    
    def _sync_order_statuses(self):
        """
        Check all PENDING/OPEN REAL orders and sync status from Zerodha
        
        Returns:
            Number of orders synced
        """
        try:
            # Find all PENDING or OPEN REAL orders
            pending_orders = Order.objects.filter(
                tag__startswith='REAL_',
                status__in=['PENDING', 'OPEN']
            ).exclude(archived=True)
            
            if not pending_orders.exists():
                return 0
            
            logger.info(f"[RealMonitor] Checking {pending_orders.count()} pending REAL order(s)...")
            
            # Initialize trader if needed
            if not self.trader:
                try:
                    self.trader = NiftyOptionsSeller(emulation=False)
                except Exception as e:
                    logger.error(f"[RealMonitor] Failed to initialize trader: {e}")
                    return 0
            
            synced_count = 0
            
            for order in pending_orders:
                try:
                    # Extract Zerodha order ID from tag
                    # Tag format: REAL_SELL_123456 or REAL_BUY_123456
                    zerodha_order_id = self._extract_zerodha_order_id(order.tag)
                    
                    if not zerodha_order_id:
                        logger.warning(f"[RealMonitor] Could not extract order ID from tag: {order.tag}")
                        continue
                    
                    # Fetch current status from Zerodha
                    details = self.trader.fetch_order_details(zerodha_order_id)
                    
                    if not details:
                        logger.warning(f"[RealMonitor] Could not fetch details for order {zerodha_order_id}")
                        continue
                    
                    zerodha_status = details.get('status', '').upper()
                    
                    # Map Zerodha status to our status
                    # Zerodha statuses: PENDING, OPEN, COMPLETE, CANCELLED, REJECTED
                    new_status = self._map_zerodha_status(zerodha_status)
                    
                    # Update if status changed
                    if new_status and new_status != order.status:
                        old_status = order.status
                        order.status = new_status
                        order.status_message = details.get('status_message')
                        order.save()
                        
                        logger.info(f"[RealMonitor] Order #{order.order_id} status updated: {old_status} → {new_status}")
                        
                        if new_status == 'COMPLETE':
                            logger.info(f"[RealMonitor]   ✓ Order FILLED!")
                            logger.info(f"[RealMonitor]   Type: {order.transaction_type}")
                            logger.info(f"[RealMonitor]   Price: {order.price}")
                            logger.info(f"[RealMonitor]   Quantity: {order.quantity}")
                        
                        synced_count += 1
                
                except Exception as e:
                    logger.error(f"[RealMonitor] Error syncing order {order.order_id}: {e}")
                    continue
            
            return synced_count
            
        except Exception as e:
            logger.error(f"[RealMonitor] Error in _sync_order_statuses: {e}")
            return 0
    
    def _extract_zerodha_order_id(self, tag):
        """
        Extract Zerodha order ID from tag
        
        Tag format: REAL_SELL_123456 or REAL_BUY_123456
        
        Args:
            tag: Order tag string
            
        Returns:
            Zerodha order ID or None
        """
        try:
            if not tag or not tag.startswith('REAL_'):
                return None
            
            parts = tag.split('_')
            if len(parts) >= 3:
                return parts[2]  # REAL_SELL_123456 -> 123456
            
            return None
        except Exception as e:
            logger.error(f"[RealMonitor] Error extracting order ID from tag '{tag}': {e}")
            return None
    
    def _map_zerodha_status(self, zerodha_status):
        """
        Map Zerodha order status to our database status
        
        Args:
            zerodha_status: Status from Zerodha API
            
        Returns:
            Mapped status or None if no change needed
        """
        status_map = {
            'COMPLETE': 'COMPLETE',
            'CANCELLED': 'CANCELLED',
            'REJECTED': 'REJECTED',
            'OPEN': 'OPEN',
            'PENDING': 'PENDING'
        }
        
        return status_map.get(zerodha_status)


# Global monitor instance
_monitor_instance = None


def get_monitor():
    """Get or create global monitor instance"""
    global _monitor_instance
    if _monitor_instance is None:
        _monitor_instance = RealTradeMonitor()
    return _monitor_instance


def start_real_trade_monitor():
    """Start the global real trade monitor"""
    monitor = get_monitor()
    monitor.start_monitoring()


def stop_real_trade_monitor():
    """Stop the global real trade monitor"""
    global _monitor_instance
    if _monitor_instance:
        _monitor_instance.stop_monitoring()


if __name__ == "__main__":
    # Test mode - requires Django to be initialized
    print("Real Trade Monitor - Test Mode")
    print("=" * 60)
    print("This module requires Django to be running.")
    print("Start it via: python manage.py runserver")
    print("=" * 60)
