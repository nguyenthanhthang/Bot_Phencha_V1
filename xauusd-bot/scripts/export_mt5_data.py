"""
MT5 Data Export Script
Export historical data from MT5 for backtesting
"""

import sys
import os
import pandas as pd
import MetaTrader5 as mt5
from datetime import datetime, timedelta
import pytz
import argparse
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def export_historical_data(symbol: str = "XAUUSDm", 
                          start_date: datetime = None,
                          end_date: datetime = None,
                          timeframes: list = None,
                          output_dir: str = "data/historical"):
    """Export historical data from MT5"""
    
    try:
        # Initialize MT5
        if not mt5.initialize():
            logger.error("Failed to initialize MT5")
            return False
        
        # Default parameters
        if start_date is None:
            start_date = datetime.now() - timedelta(days=365)  # 1 year ago
        if end_date is None:
            end_date = datetime.now()
        if timeframes is None:
            timeframes = ['M5', 'M15', 'H1', 'H4', 'D1']
        
        # Create output directory
        os.makedirs(output_dir, exist_ok=True)
        
        # Timeframe mapping
        tf_map = {
            'M1': mt5.TIMEFRAME_M1,
            'M5': mt5.TIMEFRAME_M5,
            'M15': mt5.TIMEFRAME_M15,
            'M30': mt5.TIMEFRAME_M30,
            'H1': mt5.TIMEFRAME_H1,
            'H4': mt5.TIMEFRAME_H4,
            'D1': mt5.TIMEFRAME_D1
        }
        
        logger.info(f"Exporting data for {symbol} from {start_date} to {end_date}")
        
        for tf in timeframes:
            try:
                logger.info(f"Exporting {tf} data...")
                
                # Get data
                mt5_tf = tf_map.get(tf, mt5.TIMEFRAME_M5)
                rates = mt5.copy_rates_range(symbol, mt5_tf, start_date, end_date)
                
                if rates is None or len(rates) == 0:
                    logger.warning(f"No data for {tf}")
                    continue
                
                # Convert to DataFrame
                df = pd.DataFrame(rates)
                df['time'] = pd.to_datetime(df['time'], unit='s')
                df.set_index('time', inplace=True)
                
                # Add tick_volume if not present
                if 'tick_volume' not in df.columns:
                    df['tick_volume'] = df['real_volume'] if 'real_volume' in df.columns else df['volume']
                
                # Ensure timezone
                df.index = df.index.tz_localize('UTC').tz_convert('Asia/Ho_Chi_Minh')
                
                # Save to CSV
                filename = f"{symbol}_{tf}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.csv"
                filepath = os.path.join(output_dir, filename)
                df.to_csv(filepath)
                
                logger.info(f"Saved {len(df)} bars to {filepath}")
                
            except Exception as e:
                logger.error(f"Error exporting {tf} data: {e}")
                continue
        
        logger.info("Data export completed")
        return True
        
    except Exception as e:
        logger.error(f"Error in export_historical_data: {e}")
        return False
    
    finally:
        # Terminate MT5
        mt5.shutdown()


def export_recent_data(symbol: str = "XAUUSDm", days: int = 30):
    """Export recent data for quick testing"""
    try:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        logger.info(f"Exporting recent {days} days of data for {symbol}")
        
        return export_historical_data(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
            timeframes=['M5', 'M15', 'H1'],
            output_dir="data/historical"
        )
        
    except Exception as e:
        logger.error(f"Error exporting recent data: {e}")
        return False


def main():
    """Main function with command line arguments"""
    parser = argparse.ArgumentParser(description='Export MT5 Historical Data')
    
    parser.add_argument('--symbol', type=str, default='XAUUSDm',
                       help='Symbol to export')
    parser.add_argument('--start-date', type=str, default=None,
                       help='Start date (YYYY-MM-DD)')
    parser.add_argument('--end-date', type=str, default=None,
                       help='End date (YYYY-MM-DD)')
    parser.add_argument('--timeframes', type=str, nargs='+', 
                       default=['M5', 'M15', 'H1', 'H4', 'D1'],
                       help='Timeframes to export')
    parser.add_argument('--days', type=int, default=None,
                       help='Export last N days (overrides start/end dates)')
    parser.add_argument('--output-dir', type=str, default='data/historical',
                       help='Output directory')
    
    args = parser.parse_args()
    
    try:
        if args.days:
            # Export recent data
            success = export_recent_data(args.symbol, args.days)
        else:
            # Parse dates
            start_date = None
            end_date = None
            
            if args.start_date:
                start_date = datetime.strptime(args.start_date, '%Y-%m-%d')
            if args.end_date:
                end_date = datetime.strptime(args.end_date, '%Y-%m-%d')
            
            # Export historical data
            success = export_historical_data(
                symbol=args.symbol,
                start_date=start_date,
                end_date=end_date,
                timeframes=args.timeframes,
                output_dir=args.output_dir
            )
        
        if success:
            print("Data export completed successfully!")
        else:
            print("Data export failed!")
            
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    main()
