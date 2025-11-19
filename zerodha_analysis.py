
import os
import pandas as pd
from kiteconnect import KiteConnect
import pyotp
import datetime
import time
import numpy as np

def get_historical_data(kite, instrument_token, from_date, to_date):
    """Fetches historical data for a given instrument token."""
    try:
        records = kite.historical_data(instrument_token, from_date, to_date, "day")
        return pd.DataFrame(records)
    except Exception as e:
        print(f"Error fetching historical data for {instrument_token}: {e}")
        return pd.DataFrame()

def analyze_data(df):
    """Analyzes the stock data to find ATH, post-ATH low, and breakout opportunities."""
    if df.empty:
        return None

    df['date'] = pd.to_datetime(df['date'])
    df.set_index('date', inplace=True)

    monthly_df = df.resample('M').agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last'
    })

    if monthly_df.empty:
        return None

    ath = monthly_df['high'].max()
    ath_date = monthly_df['high'].idxmax()

    post_ath_df = monthly_df[monthly_df.index > ath_date]
    post_ath_low = post_ath_df['low'].min() if not post_ath_df.empty else ath

    current_close = df['close'].iloc[-1]
    percent_from_ath = ((current_close - ath) / ath) * 100

    return {
        'ATH': ath,
        'Post_ATH_Low': post_ath_low,
        'ATH_minus_Post_ATH_Low': ath - post_ath_low,
        'Current_Close': current_close,
        'Percent_From_ATH': percent_from_ath
    }

def main():
    """Main function to run the Zerodha analysis script."""
    # Get Zerodha API credentials from environment variables
    api_key = os.environ.get("Z_API_KEY")
    api_secret = os.environ.get("Z_API_SECRET")
    user_id = os.environ.get("Z_user_id")
    password = os.environ.get("Z_password")
    twofa_key = os.environ.get("Z_twoFAKey")

    if not all([api_key, api_secret, user_id, password, twofa_key]):
        print("One or more environment variables are not set. Exiting.")
        return

    # Initialize KiteConnect client
    kite = KiteConnect(api_key=api_key)

    # Generate TOTP
    try:
        totp = pyotp.TOTP(twofa_key)
        twofa_value = totp.now()
    except Exception as e:
        print(f"Error generating TOTP: {e}")
        return

    # Generate session
    try:
        data = kite.generate_session(user_id, password, twofa_value)
        kite.set_access_token(data["access_token"])
        print("Successfully logged in to Zerodha.")
    except Exception as e:
        print(f"Login failed: {e}")
        return

    # Fetch all NSE equity instruments
    try:
        instruments = kite.instruments("NSE")
        nse_equities = [ins for ins in instruments if ins['instrument_type'] == 'EQ']
        print(f"Fetched {len(nse_equities)} NSE equity instruments.")
    except Exception as e:
        print(f"Failed to fetch instruments: {e}")
        return

    # Main data processing loop
    all_stocks_data = []
    to_date = datetime.date.today()
    from_date = to_date - datetime.timedelta(days=365 * 15) # Fetch last 15 years of data.

    for i, stock in enumerate(nse_equities):
        instrument_token = stock['instrument_token']
        tradingsymbol = stock['tradingsymbol']

        print(f"Fetching data for {tradingsymbol} ({i+1}/{len(nse_equities)})...")

        hist_data = get_historical_data(kite, instrument_token, from_date, to_date)

        if not hist_data.empty:
            hist_data['tradingsymbol'] = tradingsymbol
            all_stocks_data.append(hist_data)

        time.sleep(0.5)

    if not all_stocks_data:
        print("No historical data fetched. Exiting.")
        return

    df_all_stocks = pd.concat(all_stocks_data, ignore_index=True)
    print("Successfully fetched and combined historical data for all stocks.")

    # Analyze data for each stock
    analysis_results = []
    for symbol, group in df_all_stocks.groupby('tradingsymbol'):
        print(f"Analyzing data for {symbol}...")
        analysis = analyze_data(group.copy())
        if analysis:
            analysis['tradingsymbol'] = symbol
            analysis_results.append(analysis)

    if not analysis_results:
        print("No analysis results to process. Exiting.")
        return

    df_analysis = pd.DataFrame(analysis_results)
    print("Successfully analyzed data for all stocks.")

    # Identify stocks near breakout (within 5% of ATH)
    near_breakout_stocks = df_analysis[df_analysis['Percent_From_ATH'] >= -5]

    # Save the results to a CSV file
    output_file = 'near_breakout.csv'
    near_breakout_stocks.to_csv(output_file, index=False)
    print(f"Found {len(near_breakout_stocks)} stocks near breakout. Results saved to {output_file}.")

if __name__ == "__main__":
    main()
