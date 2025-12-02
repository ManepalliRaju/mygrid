"""
Management command to backfill expiry dates for existing strategies
"""
from django.core.management.base import BaseCommand
from trading_app.models import GridStrategy
from instruments import InstrumentsManager
import pandas as pd


class Command(BaseCommand):
    help = 'Backfill expiry dates for existing strategies'

    def handle(self, *args, **options):
        self.stdout.write('Starting expiry date backfill...')
        
        # Get all strategies without expiry
        strategies = GridStrategy.objects.filter(expiry__isnull=True)
        count = strategies.count()
        
        if count == 0:
            self.stdout.write(self.style.SUCCESS('No strategies need backfilling!'))
            return
        
        self.stdout.write(f'Found {count} strategies without expiry dates')
        
        # Load instruments
        manager = InstrumentsManager()
        df = manager.get_nifty_options()
        
        updated = 0
        failed = 0
        
        for strategy in strategies:
            try:
                # Find matching instrument
                matches = df[df['tradingsymbol'] == strategy.symbol]
                
                if matches.empty:
                    self.stdout.write(self.style.WARNING(
                        f'Strategy #{strategy.pk}: Symbol "{strategy.symbol}" not found in instruments'
                    ))
                    failed += 1
                    continue
                
                # Extract expiry
                if 'expiry' in matches.columns:
                    expiry_val = matches.iloc[0]['expiry']
                    if pd.notna(expiry_val):
                        # Convert to date if it's a datetime
                        if hasattr(expiry_val, 'date'):
                            strategy.expiry = expiry_val.date()
                        else:
                            strategy.expiry = expiry_val
                        
                        strategy.save()
                        updated += 1
                        self.stdout.write(self.style.SUCCESS(
                            f'Strategy #{strategy.pk}: Updated with expiry {strategy.expiry}'
                        ))
                    else:
                        self.stdout.write(self.style.WARNING(
                            f'Strategy #{strategy.pk}: Expiry value is null in instruments'
                        ))
                        failed += 1
                else:
                    self.stdout.write(self.style.ERROR(
                        'Expiry column not found in instruments dataframe'
                    ))
                    failed += 1
                    
            except Exception as e:
                self.stdout.write(self.style.ERROR(
                    f'Strategy #{strategy.pk}: Error - {str(e)}'
                ))
                failed += 1
        
        self.stdout.write(self.style.SUCCESS(
            f'\nBackfill complete! Updated: {updated}, Failed: {failed}'
        ))
