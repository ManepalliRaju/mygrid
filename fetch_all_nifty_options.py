#!/usr/bin/env python3
"""
Fetch ALL NIFTY Options - All Expiries
Exports complete NIFTY options chain to CSV and text file
"""

from instruments import InstrumentsManager
import pandas as pd

def fetch_all_nifty_options():
    """Fetch all NIFTY options across all expiries"""
    
    print("\n" + "="*80)
    print(" " * 20 + "FETCHING ALL NIFTY OPTIONS")
    print("="*80)
    
    # Initialize manager
    print("\n[1/3] Loading instruments database...")
    manager = InstrumentsManager()
    manager.download_instruments()
    
    # Get all NIFTY options
    print("\n[2/3] Fetching ALL NIFTY options...")
    all_nifty_options = manager.get_nifty_options()
    
    if all_nifty_options.empty:
        print("ERROR: No NIFTY options found!")
        return None
    
    total_options = len(all_nifty_options)
    print(f"Found {total_options} total NIFTY options")
    
    # Get statistics
    unique_expiries = sorted(all_nifty_options['expiry'].unique())
    unique_strikes = sorted(all_nifty_options['strike'].unique())
    
    ce_count = len(all_nifty_options[all_nifty_options['instrument_type'] == 'CE'])
    pe_count = len(all_nifty_options[all_nifty_options['instrument_type'] == 'PE'])
    
    print(f"\nStatistics:")
    print(f"  - Expiry dates: {len(unique_expiries)}")
    print(f"  - Strikes: {len(unique_strikes)}")
    print(f"  - Call options (CE): {ce_count}")
    print(f"  - Put options (PE): {pe_count}")
    print(f"\nStrike range: {int(unique_strikes[0])} to {int(unique_strikes[-1])}")
    print(f"\nExpiry dates:")
    for i, exp in enumerate(unique_expiries, 1):
        exp_count = len(all_nifty_options[all_nifty_options['expiry'] == exp])
        print(f"  {i:2}. {exp} ({exp_count} options)")
    
    # Prepare export data
    print("\n[3/3] Preparing export data...")
    
    export_data = []
    for _, row in all_nifty_options.iterrows():
        export_data.append({
            'expiry': row['expiry'],
            'strike': int(row['strike']),
            'type': row['instrument_type'],
            'symbol': row['tradingsymbol'],
            'exchange_symbol': f"{row['exchange']}:{row['tradingsymbol']}",
            'instrument_token': row['instrument_token'],
            'lot_size': row['lot_size'],
            'tick_size': row['tick_size']
        })
    
    df = pd.DataFrame(export_data)
    
    # Sort by expiry, strike, type
    df = df.sort_values(['expiry', 'strike', 'type'])
    
    return df


def save_to_csv(df, filename="all_nifty_options.csv"):
    """Save to CSV file"""
    df.to_csv(filename, index=False)
    print(f"\n[OK] Saved CSV: {filename}")
    print(f"     {len(df)} rows x {len(df.columns)} columns")


def save_to_text(df, filename="all_nifty_options.txt"):
    """Save to formatted text file"""
    with open(filename, 'w') as f:
        f.write("="*100 + "\n")
        f.write(" " * 35 + "ALL NIFTY OPTIONS\n")
        f.write("="*100 + "\n\n")
        
        # Group by expiry
        expiries = df['expiry'].unique()
        
        for expiry in expiries:
            expiry_data = df[df['expiry'] == expiry]
            
            f.write(f"\n{'='*100}\n")
            f.write(f"EXPIRY: {expiry}\n")
            f.write(f"Options: {len(expiry_data)}\n")
            f.write(f"{'='*100}\n\n")
            
            # Group by strike
            strikes = sorted(expiry_data['strike'].unique())
            
            f.write(f"{'Strike':>8} | {'Call (CE)':^40} | {'Put (PE)':^40}\n")
            f.write("-" * 100 + "\n")
            
            for strike in strikes:
                strike_data = expiry_data[expiry_data['strike'] == strike]
                
                ce = strike_data[strike_data['type'] == 'CE']
                pe = strike_data[strike_data['type'] == 'PE']
                
                ce_symbol = ce.iloc[0]['exchange_symbol'] if not ce.empty else 'N/A'
                pe_symbol = pe.iloc[0]['exchange_symbol'] if not pe.empty else 'N/A'
                
                f.write(f"{strike:>8} | {ce_symbol:40} | {pe_symbol:40}\n")
            
            f.write("\n")
        
        f.write("="*100 + "\n")
        f.write(f"TOTAL: {len(df)} options\n")
        f.write("="*100 + "\n")
    
    print(f"[OK] Saved TXT: {filename}")


def save_summary(df, filename="nifty_options_summary.txt"):
    """Save summary by expiry"""
    with open(filename, 'w') as f:
        f.write("="*80 + "\n")
        f.write(" " * 25 + "NIFTY OPTIONS SUMMARY\n")
        f.write("="*80 + "\n\n")
        
        expiries = df['expiry'].unique()
        
        f.write(f"Total Options: {len(df)}\n")
        f.write(f"Expiry Dates: {len(expiries)}\n")
        f.write(f"Unique Strikes: {len(df['strike'].unique())}\n\n")
        
        f.write("="*80 + "\n")
        f.write("BY EXPIRY DATE\n")
        f.write("="*80 + "\n\n")
        
        f.write(f"{'Expiry':^15} | {'Total':>8} | {'CE':>8} | {'PE':>8} | {'Strikes':>8}\n")
        f.write("-" * 80 + "\n")
        
        for expiry in expiries:
            expiry_data = df[df['expiry'] == expiry]
            total = len(expiry_data)
            ce = len(expiry_data[expiry_data['type'] == 'CE'])
            pe = len(expiry_data[expiry_data['type'] == 'PE'])
            strikes = len(expiry_data['strike'].unique())
            
            f.write(f"{expiry:^15} | {total:>8} | {ce:>8} | {pe:>8} | {strikes:>8}\n")
        
        f.write("\n" + "="*80 + "\n")
        
        # Strike range summary
        f.write("\nSTRIKE RANGE\n")
        f.write("-" * 80 + "\n")
        strikes = sorted(df['strike'].unique())
        f.write(f"Minimum: {int(strikes[0])}\n")
        f.write(f"Maximum: {int(strikes[-1])}\n")
        f.write(f"Total: {len(strikes)} unique strikes\n")
        
        f.write("\n")
    
    print(f"[OK] Saved Summary: {filename}")


if __name__ == "__main__":
    print("\nFetching ALL NIFTY options from instruments database...")
    
    # Fetch all options
    df = fetch_all_nifty_options()
    
    if df is not None and not df.empty:
        print("\n" + "="*80)
        print("EXPORTING TO FILES...")
        print("="*80)
        
        # Save to CSV
        save_to_csv(df, "all_nifty_options.csv")
        
        # Save to text (detailed)
        save_to_text(df, "all_nifty_options.txt")
        
        # Save summary
        save_summary(df, "nifty_options_summary.txt")
        
        print("\n" + "="*80)
        print("EXPORT COMPLETE!")
        print("="*80)
        print("\nFiles created:")
        print("  1. all_nifty_options.csv - Full data in CSV format")
        print("  2. all_nifty_options.txt - Full data formatted")
        print("  3. nifty_options_summary.txt - Summary by expiry")
        print("\n" + "="*80 + "\n")
    else:
        print("\n[ERROR] No data to export!")
