import os
import logging
from django.apps import AppConfig

logger = logging.getLogger('trading_app')


class TradingAppConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'trading_app'
    verbose_name = 'Grid Trading'
    
    def ready(self):
        """
        Auto-start monitoring services for active strategies when Django starts.
        
        This ensures continuous LTP fetching even after server restarts by:
        - Checking for ACTIVE PAPER strategies and starting Paper simulator
        - Checking for ACTIVE REAL strategies and starting Real monitor
        - Starting individual strategy monitoring threads for filled order detection
        """
        # Only run once in Django's main process (avoid duplicate execution in development auto-reloader)
        if os.environ.get('RUN_MAIN') != 'true':
            return
        
        try:
            # Import here to avoid AppRegistryNotReady error
            from .models import GridStrategy
            from paper_trade_simulator import start_paper_trade_simulator
            from real_trade_monitor import start_real_trade_monitor
            import threading
            
            logger.info("=" * 60)
            logger.info("DJANGO STARTUP - Checking for Active Strategies")
            logger.info("=" * 60)
            
            # Check for ACTIVE PAPER strategies
            paper_count = GridStrategy.objects.filter(status='ACTIVE', mode='PAPER').count()
            if paper_count > 0:
                logger.info(f"Found {paper_count} ACTIVE PAPER strategy(s)")
                logger.info("Auto-starting Paper Trade Simulator...")
                start_paper_trade_simulator()
                logger.info("✓ Paper Trade Simulator started (LTP monitoring active)")
            else:
                logger.info("No ACTIVE PAPER strategies found")
            
            # Check for ACTIVE REAL strategies
            real_count = GridStrategy.objects.filter(status='ACTIVE', mode='REAL').count()
            if real_count > 0:
                logger.info(f"Found {real_count} ACTIVE REAL strategy(s)")
                logger.info("Auto-starting Real Trade Monitor...")
                start_real_trade_monitor()
                logger.info("✓ Real Trade Monitor started (LTP monitoring active)")
            else:
                logger.info("No ACTIVE REAL strategies found")
            
            # CRITICAL: Start individual strategy monitoring threads
            # These detect filled orders and place replacement orders
            all_active = GridStrategy.objects.filter(status='ACTIVE')
            if all_active.count() > 0:
                logger.info(f"Starting {all_active.count()} strategy monitoring thread(s)...")
                
                # Import the monitoring function from views
                from .views import _monitor_strategy_orders
                
                for strategy in all_active:
                    # Start monitoring thread for this strategy
                    monitor_thread = threading.Thread(
                        target=_monitor_strategy_orders,
                        args=(strategy.pk,),
                        daemon=True,
                        name=f"Monitor-{strategy.pk}"
                    )
                    monitor_thread.start()
                    logger.info(f"  ✓ Monitor-{strategy.pk} started for {strategy.symbol}")
                
                logger.info(f"✓ All strategy monitors started")
            
            if paper_count == 0 and real_count == 0:
                logger.info("No active strategies - monitoring services idle")
            
            logger.info("=" * 60)
            
        except Exception as e:
            logger.error(f"Error in auto-start monitoring: {e}")
            # Don't crash Django startup if monitoring fails to start
            logger.error("Monitoring services will need to be started manually")
