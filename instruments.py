#!/usr/bin/env python3
"""
Zerodha Instruments Manager
Downloads and manages instrument list for finding valid trading symbols
"""

import requests
import pandas as pd
from datetime import datetime, timedelta
import os

class InstrumentsManager:
    """Manages Zerodha instruments data"""
    
    def __init__(self, cache_file="instruments.csv"):
        self.cache_file = cache_file
        self.instruments_url = "https://api.kite.trade/instruments"
        self.df = None
    
    def download_instruments(self, force=False):
        """
        Download instruments CSV from Zerodha
        
        Args:
            force: Force download even if cache exists
        
        Returns:
            DataFrame with instruments data
        """
        # Check if cache exists and is recent (< 1 day old)
        if not force and os.path.exists(self.cache_file):
            file_time = datetime.fromtimestamp(os.path.getmtime(self.cache_file))
            if datetime.now() - file_time < timedelta(days=1):
                print(f"Loading instruments from cache: {self.cache_file}")
                self.df = pd.read_csv(self.cache_file)
                return self.df
        
        print("Downloading instruments list from Zerodha...")
        try:
            response = requests.get(self.instruments_url)
            response.raise_for_status()
            
            # Save to cache
            with open(self.cache_file, 'wb') as f:
                f.write(response.content)
            
            print(f"[OK] Downloaded and cached to: {self.cache_file}")
            
            # Load into DataFrame
            self.df = pd.read_csv(self.cache_file)
            print(f"[OK] Loaded {len(self.df)} instruments")
            
            return self.df
            
        except Exception as e:
            print(f"Error downloading instruments: {e}")
            # Try to load from cache if exists
            if os.path.exists(self.cache_file):
                print("Loading from cache instead...")
                self.df = pd.read_csv(self.cache_file)
                return self.df
            raise
    
    


    def get_nifty_options(self, expiry_date=None, strike=None, option_type=None):
        """
        Get NIFTY option instruments
        
        Args:
            expiry_date: Expiry date as string 'YYYY-MM-DD' (optional)
            strike: Strike price (optional)
            option_type: 'CE' or 'PE' (optional)
        
        Returns:
            DataFrame with matching options
        """
        if self.df is None:
            self.download_instruments()
        
        # Filter for NIFTY options
        nifty_opts = self.df[
            (self.df['name'] == 'NIFTY') & 
            (self.df['segment'] == 'NFO-OPT')
        ].copy()
        
        # Apply filters
        if expiry_date:
            nifty_opts = nifty_opts[nifty_opts['expiry'] == expiry_date]
        
        if strike:
            nifty_opts = nifty_opts[nifty_opts['strike'] == strike]
        
        if option_type:
            nifty_opts = nifty_opts[nifty_opts['instrument_type'] == option_type]
        
        return nifty_opts
    
    def get_upcoming_expiries(self, limit=5):
        """Get next N expiry dates for NIFTY options"""
        if self.df is None:
            self.download_instruments()
        
        nifty_opts = self.df[
            (self.df['name'] == 'NIFTY') & 
            (self.df['segment'] == 'NFO-OPT')
        ]
        
        # Get unique expiry dates and sort
        expiries = pd.to_datetime(nifty_opts['expiry']).unique()
        # Compare dates only (not timestamps) to include today's expiry
        today = pd.Timestamp.now().date()
        expiries = sorted([e for e in expiries if e.date() >= today])[:limit]
        
        return [e.strftime('%Y-%m-%d') for e in expiries]
    
    def get_atm_strike(self, current_price=None):
        """
        Get At-The-Money strike price
        
        Args:
            current_price: Current NIFTY price (if None, estimates from available strikes)
        
        Returns:
            Nearest ATM strike
        """
        if self.df is None:
            self.download_instruments()
        
        nifty_opts = self.df[
            (self.df['name'] == 'NIFTY') & 
            (self.df['segment'] == 'NFO-OPT')
        ]
        
        strikes = sorted(nifty_opts['strike'].unique())
        
        if current_price is None:
            # Estimate from mid-range of available strikes
            current_price = strikes[len(strikes)//2]
        
        # Find nearest strike (NIFTY strikes are in multiples of 50)
        atm_strike = round(current_price / 50) * 50
        
        return atm_strike
    
    def find_options(self, expiry_date, strikes, option_types=['CE', 'PE']):
        """
        Find specific NIFTY options
        
        Args:
            expiry_date: Expiry date 'YYYY-MM-DD'
            strikes: List of strike prices
            option_types: List of option types ['CE', 'PE']
        
        Returns:
            List of dict with tradingsymbol and details
        """
        if self.df is None:
            self.download_instruments()
        
        results = []
        
        for strike in strikes:
            for opt_type in option_types:
                opts = self.get_nifty_options(
                    expiry_date=expiry_date,
                    strike=strike,
                    option_type=opt_type
                )
                
                if not opts.empty:
                    for _, row in opts.iterrows():
                        results.append({
                            'tradingsymbol': row['tradingsymbol'],
                            'exchange': row['exchange'],
                            'instrument_token': row['instrument_token'],
                            'strike': row['strike'],
                            'expiry': row['expiry'],
                            'option_type': row['instrument_type'],
                            'exchange_symbol': f"{row['exchange']}:{row['tradingsymbol']}"
                        })
        
        return results


if __name__ == "__main__":
    print("\n" + "="*80)
    print("ZERODHA INSTRUMENTS MANAGER - NIFTY OPTIONS")
    print("="*80)
    
    # Initialize manager
    manager = InstrumentsManager()
    
    # Download instruments
    manager.download_instruments()
    
  