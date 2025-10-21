#!/usr/bin/env python3
"""
Export EURUSD data from MT5 for backtesting
"""
import sys
from pathlib import Path
import pandas as pd
import MetaTrader5 as mt5
from datetime import datetime, timedelta
import pytz

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

def export_eurusd_data(symbol="EURUSDm", timeframe=mt5.TIMEFRAME_H1, days=365, output_file="eurusd_backtest.csv"):
    """
    Export EURUSD data from MT5 for backtesting
    
    Args:
        symbol: Symbol to export (default: EURUSDm)
        timeframe: MT5 timeframe (default: H1)
        days: Number of days to export (default: 365)
        output_file: Output CSV file name
    """
    print(f"Exporting {symbol} data for backtesting...")
    
    # Initialize MT5
    if not mt5.initialize():
        print("Failed to initialize MT5")
        return False
    
    try:
        # Get account info
        account_info = mt5.account_info()
        if account_info is None:
            print("Failed to get account info")
            return False
        
        print(f"Connected to account: {account_info.login}")
        
        # Calculate date range
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        print(f"Exporting data from {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
        
        # Get rates
        rates = mt5.copy_rates_range(symbol, timeframe, start_date, end_date)
        
        if rates is None or len(rates) == 0:
            print(f"No data received for {symbol}")
            return False
        
        # Convert to DataFrame
        df = pd.DataFrame(rates)
        
        # Convert timestamp to datetime
        df['datetime'] = pd.to_datetime(df['time'], unit='s')
        
        # Rename columns to match backtrader format
        df = df.rename(columns={
            'open': 'Open',
            'high': 'High', 
            'low': 'Low',
            'close': 'Close',
            'tick_volume': 'Volume'
        })
        
        # Select and reorder columns
        df = df[['datetime', 'Open', 'High', 'Low', 'Close', 'Volume']]
        
        # Remove timezone info for backtrader compatibility
        df['datetime'] = df['datetime'].dt.tz_localize(None)
        
        # Save to CSV
        output_path = ROOT / "backtest" / "data" / output_file
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        df.to_csv(output_path, index=False)
        
        print(f"[OK] Exported {len(df)} bars to {output_path}")
        print(f"Date range: {df['datetime'].min()} to {df['datetime'].max()}")
        print(f"Price range: {df['Low'].min():.5f} - {df['High'].max():.5f}")
        
        return True
        
    except Exception as e:
        print(f"Error exporting data: {e}")
        return False
    
    finally:
        mt5.shutdown()

def export_multiple_timeframes():
    """Export data for multiple timeframes"""
    timeframes = {
        'H1': mt5.TIMEFRAME_H1,
        'H4': mt5.TIMEFRAME_H4,
        'D1': mt5.TIMEFRAME_D1
    }
    
    for tf_name, tf_value in timeframes.items():
        output_file = f"eurusd_{tf_name.lower()}_backtest.csv"
        print(f"\n=== Exporting {tf_name} data ===")
        export_eurusd_data(timeframe=tf_value, output_file=output_file)

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Export MT5 data for backtesting")
    parser.add_argument("--symbol", default="EURUSDm", help="Symbol to export")
    parser.add_argument("--timeframe", default="H1", choices=["M1", "M5", "M15", "M30", "H1", "H4", "D1"], help="Timeframe")
    parser.add_argument("--days", type=int, default=365, help="Number of days to export")
    parser.add_argument("--output", default="eurusd_backtest.csv", help="Output file name")
    parser.add_argument("--all", action="store_true", help="Export all timeframes")
    
    args = parser.parse_args()
    
    if args.all:
        export_multiple_timeframes()
    else:
        # Map timeframe string to MT5 constant
        tf_map = {
            "M1": mt5.TIMEFRAME_M1,
            "M5": mt5.TIMEFRAME_M5,
            "M15": mt5.TIMEFRAME_M15,
            "M30": mt5.TIMEFRAME_M30,
            "H1": mt5.TIMEFRAME_H1,
            "H4": mt5.TIMEFRAME_H4,
            "D1": mt5.TIMEFRAME_D1
        }
        
        timeframe = tf_map.get(args.timeframe, mt5.TIMEFRAME_H1)
        export_eurusd_data(args.symbol, timeframe, args.days, args.output)
