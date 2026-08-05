"""
Views - Add symbol search API endpoint
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from decimal import Decimal
import threading
import requests
import logging

from .models import GridStrategy, Order
from .forms import GridStrategyForm
from .constants import NIFTY_LOT_SIZE

# Import existing modules WITHOUT modification
from trader import NiftyOptionsSeller
from instruments import InstrumentsManager
from database import DatabaseManager
from paper_trade_simulator import start_paper_trade_simulator
from real_trade_monitor import start_real_trade_monitor

# Initialize logger
logger = logging.getLogger('trading_app')


def dashboard(request):
    """Main dashboard"""
    logger.info("=" * 60)
    logger.info("DASHBOARD ACCESSED")
    logger.info("=" * 60)
    
    strategies = GridStrategy.objects.all()[:10]
    
    # Get all existing strategy IDs
    all_strategy_ids = list(GridStrategy.objects.values_list('pk', flat=True))
    
    # Only count orders that belong to existing strategies (exclude archived)
    # Build Q filter for all existing strategy tags
    from django.db.models import Q
    strategy_filter = Q()
    for strategy_id in all_strategy_ids:
        strategy_filter |= Q(tag__contains=f'STRATEGY_{strategy_id}')
    
    # If no strategies exist, don't apply the filter (will result in 0 orders)
    if all_strategy_ids:
        existing_strategy_orders = Order.objects.filter(archived=False).filter(strategy_filter)
    else:
        existing_strategy_orders = Order.objects.none()
    
    stats = {
        'total_orders': existing_strategy_orders.count(),
        'active_strategies': GridStrategy.objects.filter(status='ACTIVE').count(),
        'completed_orders': existing_strategy_orders.filter(status='COMPLETE').count(),
        'paper_mode': GridStrategy.objects.filter(mode='PAPER', status='ACTIVE').count(),
    }
    
    logger.info(f"Stats: {stats}")
    
    # Attach orders to each strategy for the expanded view
    for strategy in strategies:
        all_orders = Order.objects.filter(tag__contains=f'STRATEGY_{strategy.pk}', archived=False).order_by('-created_at')
        
        # Get top 10 buy orders and calculate lots
        buy_orders = list(all_orders.filter(transaction_type='BUY')[:10])
        for order in buy_orders:
            order.lots = int(order.quantity / NIFTY_LOT_SIZE)
        strategy.buy_orders = buy_orders

        # Get top 10 sell orders and calculate lots
        sell_orders = list(all_orders.filter(transaction_type='SELL')[:10])
        for order in sell_orders:
            order.lots = int(order.quantity / NIFTY_LOT_SIZE)
        strategy.sell_orders = sell_orders
    
    return render(request, 'dashboard.html', {
        'strategies': strategies,
        'stats': stats,
    })


def strategy_create(request):
    """Create new strategy"""
    logger.info("=" * 80)
    logger.info("STRATEGY CREATE - New Request")
    
    if request.method == 'POST':
        logger.info("POST request received for strategy creation")
        form = GridStrategyForm(request.POST)
        
        if form.is_valid():
            strategy = form.save(commit=False)
            
            logger.info(f"Form validated successfully")
            logger.info(f"  Symbol: {strategy.symbol}")
            logger.info(f"  Strike: {strategy.strike}")
            logger.info(f"  Grid Gap: {strategy.grid_gap}")
            logger.info(f"  Grid Levels: {strategy.grid_levels}")
            logger.info(f"  Grid Multiplier: {strategy.grid_multiplier}")
            logger.info(f"  Mode: {strategy.mode}")
            logger.info(f"  Form Input Quantity (Lots): {strategy.quantity}")
            
            # Convert Lots to Quantity (1 Lot = NIFTY_LOT_SIZE)
            # The form input 'quantity' is treated as lots by the user
            strategy.quantity = strategy.quantity * NIFTY_LOT_SIZE
            
            logger.info(f"  Converted Quantity: {strategy.quantity}")
            
            # Extract Option Type (CE/PE) from symbol
            if strategy.symbol.endswith('CE'):
                strategy.option_type = 'CE'
            elif strategy.symbol.endswith('PE'):
                strategy.option_type = 'PE'
            
            # Fetch LTP using existing instruments manager
            ltp_fetched = False
            try:
                logger.info(f"Fetching LTP for symbol: {strategy.symbol}")
                manager = InstrumentsManager()
                df = manager.get_nifty_options()
                matches = df[df['tradingsymbol'] == strategy.symbol]
                
                if matches.empty:
                    logger.error(f"Symbol '{strategy.symbol}' not found in instruments")
                    messages.error(request, f'Symbol "{strategy.symbol}" not found in instruments. Please check symbol name.')
                    return render(request, 'strategy_form.html', {'form': form})
                
                # Get instrument details
                instrument_token = int(matches.iloc[0]['instrument_token'])
                strategy.strike = Decimal(str(matches.iloc[0]['strike']))
                
                # Extract and save expiry date
                if 'expiry' in matches.columns:
                    import pandas as pd
                    expiry_val = matches.iloc[0]['expiry']
                    if pd.notna(expiry_val):
                        # Convert to date if it's a datetime
                        if hasattr(expiry_val, 'date'):
                            strategy.expiry = expiry_val.date()
                        else:
                            strategy.expiry = expiry_val
                        logger.info(f"Expiry date: {strategy.expiry}")
                
                logger.info(f"Instrument token: {instrument_token}")
                
                # Use existing trader to get LTP
                trader = NiftyOptionsSeller(emulation=(strategy.mode=='PAPER'))
                logger.info(f"Fetching LTP for symbol: {strategy.symbol}")
                ltp = trader.get_ltp(strategy.symbol)  # Use symbol for fallback support
                
                if not ltp:
                    logger.warning(f"Could not fetch LTP for {strategy.symbol}")
                
                if ltp:
                    strategy.ltp = Decimal(str(ltp))
                    # Calculate grid base (same logic as grid_strategy_v2.py)
                    gap = float(strategy.grid_gap)
                    strategy.grid_base = Decimal(str(round(ltp / gap) * gap))
                    ltp_fetched = True
                    logger.info(f"LTP fetched successfully: {ltp}")
                    logger.info(f"Calculated Grid Base: {strategy.grid_base}")
                    messages.success(request, f'Symbol found! LTP: {ltp:.2f}, Grid Base: {strategy.grid_base}')
                else:
                    logger.warning(f"Could not fetch LTP for {strategy.symbol}")
                    messages.warning(request, 'Symbol found but could not fetch LTP. Strategy saved, you can set LTP manually.')
                    
            except Exception as e:
                logger.exception(f"Error in strategy_create: {e}")
                messages.error(request, f'Error: {str(e)}')
            
            strategy.save()
            logger.info(f"Strategy saved with ID: {strategy.pk}")
            logger.info("=" * 80)
            messages.info(request, f'Strategy created with ID #{strategy.pk}')
            return redirect('strategy_detail', pk=strategy.pk)
        else:
            logger.warning(f"Form validation failed: {form.errors}")
    else:
        logger.info("GET request - Displaying strategy creation form")
        form = GridStrategyForm()
    
    return render(request, 'strategy_form.html', {'form': form})


def symbol_search(request):
    """AJAX endpoint for symbol search/autocomplete"""
    query = request.GET.get('q', '').strip()
    expiry = request.GET.get('expiry', '').strip()
    
    if not query or len(query) < 3:
        return JsonResponse({'symbols': []})
    
    try:
        manager = InstrumentsManager()
        df = manager.get_nifty_options()
        
        # Filter by expiry if provided
        if expiry:
            df = df[df['expiry'] == expiry]
        
        # Filter by query in tradingsymbol
        matches = df[df['tradingsymbol'].str.contains(query, case=False, na=False)]
        matches = matches.sort_values(['expiry', 'strike']).head(20)
        
        symbols = []
        for _, row in matches.iterrows():
            symbols.append({
                'symbol': row['tradingsymbol'],
                'strike': float(row['strike']),
                'expiry': str(row['expiry']),
                'type': row['instrument_type'],
            })
        
        return JsonResponse({'symbols': symbols})
    except Exception as e:
        logger.exception(f"symbol_search failed for query '{query}': {e}")
        return JsonResponse({'symbols': [], 'error': str(e)})


def strategy_detail(request, pk):
    """View strategy details"""
    strategy = get_object_or_404(GridStrategy, pk=pk)
    
    # Get orders created by this strategy (if any)
    # Orders are tagged in database.py with tag field
    all_orders = Order.objects.filter(tag__contains=f'STRATEGY_{pk}').order_by('-created_at')
    
    # Separate SELL and BUY orders
    sell_orders = all_orders.filter(transaction_type='SELL')[:20]
    buy_orders = all_orders.filter(transaction_type='BUY')[:20]
    
    return render(request, 'strategy_detail.html', {
        'strategy': strategy,
        'sell_orders': sell_orders,
        'buy_orders': buy_orders,
    })


def strategy_start(request, pk):
    """
    Start strategy using EXISTING grid_strategy_v2.py logic
    This runs grid placement in background thread
    """
    logger.info("=" * 80)
    logger.info(f"STRATEGY START - Strategy ID: {pk}")
    
    strategy = get_object_or_404(GridStrategy, pk=pk)
    
    if strategy.status != 'PENDING':
        logger.warning(f"Cannot start strategy {pk} - Status is {strategy.status}, not PENDING")
        messages.error(request, 'Strategy already started or not in PENDING status')
        return redirect('strategy_detail', pk=pk)
    
    # Mark as starting
    strategy.status = 'ACTIVE'
    strategy.started_at = timezone.now()
    strategy.save()
    
    logger.info(f"Strategy {pk} marked as ACTIVE")
    logger.info(f"  Symbol: {strategy.symbol}")
    logger.info(f"  Grid Base: {strategy.grid_base}")
    logger.info(f"  Grid Gap: {strategy.grid_gap}")
    logger.info(f"  Grid Levels: {strategy.grid_levels}")
    logger.info(f"  Quantity: {strategy.quantity}")
    logger.info(f"  Mode: {strategy.mode}")
    
    # Run grid placement using existing trader and database
    def run_grid():
        try:
            logger.info(f"[Thread-{pk}] Starting grid placement thread")
            # Use existing NiftyOptionsSeller (no modifications)
            trader = NiftyOptionsSeller(emulation=(strategy.mode=='PAPER'))
            db = DatabaseManager()
            
            # Place initial SELL orders at grid levels
            # This mimics grid_strategy_v2.py lines 143-156
            grid_base = float(strategy.grid_base)
            grid_gap = float(strategy.grid_gap)
            
            logger.info(f"[Thread-{pk}] Placing {strategy.grid_levels} orders")
            
            for i in range(1, strategy.grid_levels + 1):
                price = grid_base + (i * grid_gap)
                price = round(price, 2)
                
                try:
                    logger.info(f"[Thread-{pk}] Level {i}/{strategy.grid_levels} - Placing SELL at {price}")
                    # Use existing trader.sell_option method
                    order_id = trader.sell_option(
                        strategy.symbol,
                        strategy.quantity,
                        price
                    )
                    logger.info(f"[Thread-{pk}] Order placed - ID: {order_id}")
                    
                    # Tag the order to link it to this strategy
                    # We need to wait briefly for DB insert by trader.py
                    import time
                    time.sleep(0.2)
                    try:
                        order = Order.objects.get(order_id=order_id)
                        order.tag = f"STRATEGY_{strategy.pk}"
                        order.save()
                        logger.debug(f"[Thread-{pk}] Order {order_id} tagged with STRATEGY_{strategy.pk}")
                    except Exception as e:
                        logger.error(f"[Thread-{pk}] Failed to tag order {order_id}: {e}")
                        
                except Exception as e:
                    logger.error(f"[Thread-{pk}] ✗ Failed to place order level {i}: {e}")
            
            logger.info(f"[Thread-{pk}] Grid placement completed")
                    
        except Exception as e:
            logger.exception(f"[Thread-{pk}] Grid execution error: {e}")
            strategy.status = 'FAILED'
            strategy.save()
    
    # Start grid in background
    thread = threading.Thread(target=run_grid, daemon=True)
    thread.start()
    
    # Start monitoring service in background
    monitor_thread = threading.Thread(target=_monitor_strategy_orders, args=(pk,), daemon=True)
    monitor_thread.start()
    
    # Start appropriate monitoring service based on mode
    if strategy.mode == 'PAPER':
        logger.info(f"Starting Paper Trade Simulator for strategy {pk}...")
        start_paper_trade_simulator()
        logger.info("Paper Trade Simulator is now active - orders will auto-fill when market prices are met")
    else:  # REAL mode
        logger.info(f"Starting Real Trade Monitor for strategy {pk}...")
        start_real_trade_monitor()
        logger.info("Real Trade Monitor is now active - order statuses will be synced from Zerodha")
    
    logger.info(f"Background threads started for strategy {pk} (Grid Placement + Order Monitoring)")
    logger.info("=" * 80)
    messages.success(request, f'Strategy started! Placing {strategy.grid_levels} orders and monitoring for fills...')
    return redirect('monitor', pk=pk)


def _monitor_strategy_orders(strategy_id):
    """
    Background service to monitor filled orders and place replacement orders.
    Implements the grid trading logic:
    - SELL filled → Place BUY at (filled_price - grid_gap * grid_multiplier)
    - BUY filled → Place SELL at (filled_price + grid_gap * grid_multiplier)
    """
    import time
    from decimal import Decimal
    
    logger.info(f"[Monitor-{strategy_id}] Order monitoring service started")
    
    # Track processed orders to avoid duplicates
    processed_orders = set()
    
    while True:
        try:
            # Check if strategy still exists and is ACTIVE
            try:
                strategy = GridStrategy.objects.get(pk=strategy_id)
            except GridStrategy.DoesNotExist:
                logger.info(f"[Monitor-{strategy_id}] Strategy deleted, stopping monitor")
                break
            
            if strategy.status != 'ACTIVE':
                logger.info(f"[Monitor-{strategy_id}] Strategy status is {strategy.status}, stopping monitor")
                break
            
            # Find all COMPLETE orders for this strategy that haven't been processed
            filled_orders = Order.objects.filter(
                tag__contains=f'STRATEGY_{strategy_id}',
                status='COMPLETE'
            ).exclude(
                order_id__in=processed_orders
            )
            
            for filled_order in filled_orders:
                try:
                    logger.info(f"[Monitor-{strategy_id}] ═══════════════════════════════════")
                    logger.info(f"[Monitor-{strategy_id}] FILLED ORDER DETECTED!")
                    logger.info(f"[Monitor-{strategy_id}]   Order ID: {filled_order.order_id}")
                    logger.info(f"[Monitor-{strategy_id}]   Type: {filled_order.transaction_type}")
                    logger.info(f"[Monitor-{strategy_id}]   Price: {filled_order.price}")
                    logger.info(f"[Monitor-{strategy_id}]   Quantity: {filled_order.quantity}")
                    
                    # Mark as processed immediately
                    processed_orders.add(filled_order.order_id)
                    
                    # Calculate replacement order price
                    filled_price = float(filled_order.price)
                    grid_gap = float(strategy.grid_gap)
                    grid_multiplier = float(strategy.grid_multiplier)
                    
                    # Initialize trader
                    trader = NiftyOptionsSeller(emulation=(strategy.mode == 'PAPER'))
                    
                    if filled_order.transaction_type == 'SELL':
                        # SELL filled → Place BUY order
                        buy_price = filled_price - (grid_gap * grid_multiplier)
                        buy_price = round(buy_price, 2)
                        
                        logger.info(f"[Monitor-{strategy_id}] Placing BUY order at {buy_price}")
                        
                        new_order_id = trader.buy_option(
                            strategy.symbol,
                            strategy.quantity,
                            buy_price
                        )
                        
                        logger.info(f"[Monitor-{strategy_id}] ✓ BUY order placed - Order ID: {new_order_id}")
                        
                        # Tag the new order and store entry price for PnL calculation
                        time.sleep(0.2)
                        try:
                            new_order = Order.objects.get(order_id=new_order_id)
                            new_order.tag = f"STRATEGY_{strategy_id}|ENTRY_{filled_price}"
                            new_order.save()
                            logger.debug(f"[Monitor-{strategy_id}] New order tagged with entry price {filled_price}")
                        except Exception as e:
                            logger.error(f"[Monitor-{strategy_id}] Failed to tag new order: {e}")
                    
                    elif filled_order.transaction_type == 'BUY':
                        # BUY filled → Place SELL order
                        sell_price = filled_price + (grid_gap * grid_multiplier)
                        sell_price = round(sell_price, 2)
                        
                        # CALCULATE REALIZED PnL (if this BUY completed a SELL→BUY cycle)
                        try:
                            # Extract entry price from tag (format: STRATEGY_X|ENTRY_Y)
                            if filled_order.tag and '|ENTRY_' in filled_order.tag:
                                parts = filled_order.tag.split('|ENTRY_')
                                if len(parts) == 2:
                                    entry_price = float(parts[1])
                                    # PnL = (Sell Price - Buy Price) × Quantity
                                    pnl = (entry_price - filled_price) * filled_order.quantity
                                    
                                    # Update strategy's realized PnL
                                    strategy.realized_pnl = Decimal(str(strategy.realized_pnl)) + Decimal(str(pnl))
                                    strategy.save(update_fields=['realized_pnl'])
                                    
                                    logger.info(f"[Monitor-{strategy_id}] ╔═══════════════════════════════════════╗")
                                    logger.info(f"[Monitor-{strategy_id}] ║ 💰 PnL REALIZED!                     ║")
                                    logger.info(f"[Monitor-{strategy_id}] ╠═══════════════════════════════════════╣")
                                    logger.info(f"[Monitor-{strategy_id}] ║ Entry (SELL): ₹{entry_price:.2f}")
                                    logger.info(f"[Monitor-{strategy_id}] ║ Exit (BUY):   ₹{filled_price:.2f}")
                                    logger.info(f"[Monitor-{strategy_id}] ║ Quantity:     {filled_order.quantity}")
                                    logger.info(f"[Monitor-{strategy_id}] ║ This Trade:   ₹{pnl:.2f}")
                                    logger.info(f"[Monitor-{strategy_id}] ║ Total PnL:    ₹{strategy.realized_pnl:.2f}")
                                    logger.info(f"[Monitor-{strategy_id}] ╚═══════════════════════════════════════╝")
                        except Exception as e:
                            logger.error(f"[Monitor-{strategy_id}] Error calculating PnL: {e}")
                        
                        logger.info(f"[Monitor-{strategy_id}] Placing SELL order at {sell_price}")
                        
                        new_order_id = trader.sell_option(
                            strategy.symbol,
                            strategy.quantity,
                            sell_price
                        )
                        
                        logger.info(f"[Monitor-{strategy_id}] ✓ SELL order placed - Order ID: {new_order_id}")
                        
                        # Tag the new order and store entry price for next PnL calculation
                        time.sleep(0.2)
                        try:
                            new_order = Order.objects.get(order_id=new_order_id)
                            new_order.tag = f"STRATEGY_{strategy_id}|ENTRY_{filled_price}"
                            new_order.save()
                            logger.debug(f"[Monitor-{strategy_id}] New order tagged with entry price {filled_price}")
                        except Exception as e:
                            logger.error(f"[Monitor-{strategy_id}] Failed to tag new order: {e}")
                    
                    logger.info(f"[Monitor-{strategy_id}] ═══════════════════════════════════")
                    
                except Exception as e:
                    logger.exception(f"[Monitor-{strategy_id}] Error processing filled order {filled_order.order_id}: {e}")
            
            # Wait 5 seconds before next check
            time.sleep(5)
            
        except Exception as e:
            logger.exception(f"[Monitor-{strategy_id}] Critical error in monitoring loop: {e}")
            # Wait a bit before retrying
            time.sleep(10)
    
    logger.info(f"[Monitor-{strategy_id}] Order monitoring service stopped")


def strategy_stop(request, pk):
    """Stop strategy (do not cancel orders)"""
    logger.info(f"STRATEGY STOP - Strategy ID: {pk}")
    strategy = get_object_or_404(GridStrategy, pk=pk)
    
    # Just update status, do NOT cancel orders
    strategy.status = 'STOPPED'
    strategy.save()
    logger.info(f"Strategy {pk} set to STOPPED status. Orders remain active.")
    
    messages.warning(request, 'Strategy stopped. Orders remain active.')
    return redirect('dashboard')


def strategy_resume(request, pk):
    """Resume a stopped strategy"""
    logger.info(f"STRATEGY RESUME - Strategy ID: {pk}")
    strategy = get_object_or_404(GridStrategy, pk=pk)
    
    if strategy.status == 'STOPPED':
        strategy.status = 'ACTIVE'
        strategy.save()
        logger.info(f"Strategy {pk} resumed - Status changed from STOPPED to ACTIVE")
        messages.success(request, 'Strategy resumed. Status set to ACTIVE.')
    else:
        logger.warning(f"Cannot resume strategy {pk} - Current status is {strategy.status}, not STOPPED")
        messages.warning(request, 'Strategy is not in STOPPED state.')
        
    return redirect('dashboard')


def strategy_delete(request, pk):
    """Delete strategy and cancel open orders"""
    logger.info(f"STRATEGY DELETE - Strategy ID: {pk}")
    strategy = get_object_or_404(GridStrategy, pk=pk)
    
    # Cancel associated orders before deleting
    _cancel_strategy_orders(strategy)
    
    strategy.delete()
    logger.info(f"Strategy {pk} deleted successfully")
    messages.success(request, 'Strategy deleted.')
    return redirect('dashboard')


def global_reset(request):
    """Archive all orders and delete all strategies (preserves order history)"""
    logger.info("=" * 80)
    logger.info("GLOBAL RESET INITIATED (ARCHIVE MODE)")
    try:
        # 1. Cancel all active orders (Paper and Real)
        # Real Mode Cancellation
        try:
            logger.info("Cancelling REAL mode orders...")
            trader_real = NiftyOptionsSeller(emulation=False)
            trader_real.cancel_all_orders()
            logger.info("REAL mode orders cancelled")
        except Exception as e:
            logger.error(f"Error cancelling real orders: {e}")
            
        # Paper Mode Cancellation (DB Update)
        try:
            logger.info("Cancelling PAPER mode orders...")
            trader_paper = NiftyOptionsSeller(emulation=True)
            trader_paper.cancel_all_orders()
            logger.info("PAPER mode orders cancelled")
        except Exception as e:
            logger.error(f"Error cancelling paper orders: {e}")

        # 2. Archive all orders instead of deleting
        orders_count = Order.objects.filter(archived=False).count()
        Order.objects.filter(archived=False).update(archived=True)
        logger.info(f"Archived {orders_count} orders")
        
        # 3. Delete all strategies
        strategies_count = GridStrategy.objects.count()
        GridStrategy.objects.all().delete()
        logger.info(f"Deleted {strategies_count} strategies")
        
        logger.info("GLOBAL RESET COMPLETED")
        logger.info("=" * 80)
        messages.success(request, f'System Reset: {strategies_count} strategies deleted, {orders_count} orders archived (preserved in database).')
        
    except Exception as e:
        logger.exception(f"Reset failed: {e}")
        messages.error(request, f'Reset failed: {str(e)}')
        
    return redirect('dashboard')


def _cancel_strategy_orders(strategy):
    """Helper to cancel orders for a strategy"""
    logger.info(f"Cancelling orders for strategy {strategy.pk}")
    # Find active orders for this strategy
    # We look for orders with tag containing STRATEGY_{pk}
    orders = Order.objects.filter(
        tag__contains=f'STRATEGY_{strategy.pk}',
        status__in=['OPEN', 'PENDING', 'TRIGGER PENDING']
    )
    
    if not orders.exists():
        logger.info(f"No active orders found for strategy {strategy.pk}")
        return

    logger.info(f"Found {orders.count()} active orders to cancel")
    try:
        trader = NiftyOptionsSeller(emulation=(strategy.mode=='PAPER'))
        
        for order in orders:
            logger.info(f"Cancelling order #{order.order_id}...")
            
            if strategy.mode == 'PAPER':
                # For paper, just update DB
                order.status = 'CANCELLED'
                order.save()
                logger.info(f"Order {order.order_id} cancelled (PAPER mode)")
            else:
                # For real, call Zerodha API
                try:
                    # Replicate trader.py cancellation logic
                    url = f"{trader.base_url}/oms/orders/regular/{order.order_id}"
                    response = requests.delete(url, headers=trader.headers)
                    
                    if response.status_code == 200:
                        order.status = 'CANCELLED'
                        order.save()
                        logger.info(f"Order {order.order_id} cancelled (REAL mode)")
                    else:
                        logger.error(f"Failed to cancel real order {order.order_id}: {response.text}")
                except Exception as e:
                    logger.error(f"Error cancelling real order {order.order_id}: {e}")
                    
    except Exception as e:
        logger.exception(f"Error initializing trader for cancellation: {e}")


def monitor(request, pk):
    """Monitor active strategy"""
    strategy = get_object_or_404(GridStrategy, pk=pk)
    
    return render(request, 'monitor.html', {
        'strategy': strategy,
    })


def orders_list(request):
    """List all strategies for order viewing"""
    strategies = GridStrategy.objects.all().order_by('-created_at')
    
    # Add order count for each strategy (exclude archived)
    for strategy in strategies:
        strategy.order_count = Order.objects.filter(tag__contains=f'STRATEGY_{strategy.pk}', archived=False).count()
        strategy.buy_count = Order.objects.filter(tag__contains=f'STRATEGY_{strategy.pk}', transaction_type='BUY', archived=False).count()
        strategy.sell_count = Order.objects.filter(tag__contains=f'STRATEGY_{strategy.pk}', transaction_type='SELL', archived=False).count()
    
    return render(request, 'orders.html', {'strategies': strategies})


def strategy_orders(request, pk):
    """Display buy and sell orders separately for a specific strategy"""
    strategy = get_object_or_404(GridStrategy, pk=pk)
    
    # Get all non-archived orders for this strategy
    all_orders = Order.objects.filter(tag__contains=f'STRATEGY_{pk}', archived=False).order_by('-created_at')
    
    # Separate SELL and BUY orders
    sell_orders = all_orders.filter(transaction_type='SELL')
    buy_orders = all_orders.filter(transaction_type='BUY')
    
    return render(request, 'strategy_orders.html', {
        'strategy': strategy,
        'sell_orders': sell_orders,
        'buy_orders': buy_orders,
    })


def api_orders_update(request):
    """API to get latest orders (AJAX)"""
    orders = Order.objects.all()[:20]
    data = [{
        'order_id': str(o.order_id),
        'symbol': o.tradingsymbol,
        'type': o.transaction_type,
        'price': str(o.price),
        'qty': o.quantity,
        'status': o.status,
        'created': o.created_at.strftime('%H:%M:%S'),
    } for o in orders]
    
    return JsonResponse({'orders': data})


def api_strategy_updates(request):
    """API to get live strategy updates (LTP and PnL) for AJAX"""
    strategies = GridStrategy.objects.all()
    data = [{
        'id': s.pk,
        'ltp': str(s.ltp) if s.ltp else None,
        'pnl': str(s.realized_pnl) if s.realized_pnl else '0.00',
        'status': s.status,
    } for s in strategies]
    
    return JsonResponse({'strategies': data})
