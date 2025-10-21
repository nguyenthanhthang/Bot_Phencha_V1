"""
Export Real MT5 Data 2025 to CSV Files
Xuất dữ liệu thật từ MT5 năm 2025 thành các file CSV
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import pytz
import MetaTrader5 as mt5

def connect_mt5():
    """Kết nối MT5"""
    if not mt5.initialize():
        print("MT5 initialize failed")
        return False
    print("MT5 connected successfully")
    return True

def export_mt5_data_2025():
    """Export dữ liệu MT5 năm 2025"""
    print("=== Exporting Real MT5 Data 2025 ===")
    
    # Connect to MT5
    if not connect_mt5():
        print("Failed to connect to MT5")
        return
    
    # Tạo thư mục data nếu chưa có
    os.makedirs('data/real_mt5_2025', exist_ok=True)
    
    # Các symbol để test
    symbols = ['XAUUSD', 'XAUUSDm', 'EURUSD', 'GBPUSD', 'USDJPY']
    
    # Các timeframe
    timeframes = {
        'M1': mt5.TIMEFRAME_M1,
        'M5': mt5.TIMEFRAME_M5,
        'M15': mt5.TIMEFRAME_M15,
        'H1': mt5.TIMEFRAME_H1,
        'H4': mt5.TIMEFRAME_H4,
        'D1': mt5.TIMEFRAME_D1
    }
    
    # Các giai đoạn trong năm 2025
    periods = [
        ('2025-01-01', '2025-03-31', 'Q1_2025'),
        ('2025-04-01', '2025-06-30', 'Q2_2025'),
        ('2025-07-01', '2025-09-30', 'Q3_2025'),
        ('2025-10-01', '2025-12-31', 'Q4_2025'),
        ('2025-01-01', '2025-12-31', 'Full_2025')
    ]
    
    for symbol in symbols:
        print(f"\n=== Processing {symbol} ===")
        
        for start_date, end_date, period_name in periods:
            print(f"Exporting {symbol} {period_name} ({start_date} to {end_date})")
            
            # Convert dates
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
            
            for tf_name, tf_code in timeframes.items():
                try:
                    # Get data from MT5
                    rates = mt5.copy_rates_range(symbol, tf_code, start_dt, end_dt)
                    
                    if rates is not None and len(rates) > 0:
                        # Convert to DataFrame
                        df = pd.DataFrame(rates)
                        df['time'] = pd.to_datetime(df['time'], unit='s')
                        df.set_index('time', inplace=True)
                        
                        # Save to CSV
                        filename = f"data/real_mt5_2025/{symbol}_{tf_name}_{period_name}.csv"
                        df.to_csv(filename)
                        print(f"  {tf_name}: {len(df)} bars -> {filename}")
                    else:
                        print(f"  {tf_name}: No data available")
                        
                except Exception as e:
                    print(f"  {tf_name}: Error - {e}")
    
    # Export thêm dữ liệu chi tiết cho XAUUSDm (vàng)
    print(f"\n=== Exporting Detailed XAUUSDm Data ===")
    symbol = 'XAUUSDm'
    
    # Export theo tháng
    months = [
        ('2025-01-01', '2025-01-31', 'Jan_2025'),
        ('2025-02-01', '2025-02-28', 'Feb_2025'),
        ('2025-03-01', '2025-03-31', 'Mar_2025'),
        ('2025-04-01', '2025-04-30', 'Apr_2025'),
        ('2025-05-01', '2025-05-31', 'May_2025'),
        ('2025-06-01', '2025-06-30', 'Jun_2025'),
        ('2025-07-01', '2025-07-31', 'Jul_2025'),
        ('2025-08-01', '2025-08-31', 'Aug_2025'),
        ('2025-09-01', '2025-09-30', 'Sep_2025'),
        ('2025-10-01', '2025-10-31', 'Oct_2025'),
        ('2025-11-01', '2025-11-30', 'Nov_2025'),
        ('2025-12-01', '2025-12-31', 'Dec_2025')
    ]
    
    for start_date, end_date, month_name in months:
        print(f"Exporting {symbol} {month_name}")
        
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        
        for tf_name, tf_code in timeframes.items():
            try:
                rates = mt5.copy_rates_range(symbol, tf_code, start_dt, end_dt)
                
                if rates is not None and len(rates) > 0:
                    df = pd.DataFrame(rates)
                    df['time'] = pd.to_datetime(df['time'], unit='s')
                    df.set_index('time', inplace=True)
                    
                    filename = f"data/real_mt5_2025/{symbol}_{tf_name}_{month_name}.csv"
                    df.to_csv(filename)
                    print(f"  {tf_name}: {len(df)} bars -> {filename}")
                else:
                    print(f"  {tf_name}: No data available")
                    
            except Exception as e:
                print(f"  {tf_name}: Error - {e}")
    
    # Export dữ liệu gần đây nhất (last 30 days)
    print(f"\n=== Exporting Recent Data (Last 30 Days) ===")
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)
    
    for tf_name, tf_code in timeframes.items():
        try:
            rates = mt5.copy_rates_range(symbol, tf_code, start_date, end_date)
            
            if rates is not None and len(rates) > 0:
                df = pd.DataFrame(rates)
                df['time'] = pd.to_datetime(df['time'], unit='s')
                df.set_index('time', inplace=True)
                
                filename = f"data/real_mt5_2025/{symbol}_{tf_name}_Recent_30days.csv"
                df.to_csv(filename)
                print(f"  {tf_name}: {len(df)} bars -> {filename}")
            else:
                print(f"  {tf_name}: No data available")
                
        except Exception as e:
            print(f"  {tf_name}: Error - {e}")
    
    # Tạo file summary
    print(f"\n=== Creating Summary File ===")
    summary_data = []
    
    # Scan all exported files
    import glob
    csv_files = glob.glob('data/real_mt5_2025/*.csv')
    
    for file in csv_files:
        try:
            df = pd.read_csv(file, index_col=0)
            summary_data.append({
                'file': file,
                'symbol': file.split('_')[0].split('/')[-1],
                'timeframe': file.split('_')[1],
                'period': file.split('_')[2].replace('.csv', ''),
                'bars': len(df),
                'start_date': df.index[0] if len(df) > 0 else None,
                'end_date': df.index[-1] if len(df) > 0 else None,
                'price_range': f"{df['low'].min():.2f} - {df['high'].max():.2f}" if len(df) > 0 else "N/A"
            })
        except Exception as e:
            print(f"Error reading {file}: {e}")
    
    # Save summary
    summary_df = pd.DataFrame(summary_data)
    summary_df.to_csv('data/real_mt5_2025/SUMMARY.csv', index=False)
    print(f"Summary saved to: data/real_mt5_2025/SUMMARY.csv")
    
    # Print summary
    print(f"\n=== Export Summary ===")
    print(f"Total files exported: {len(csv_files)}")
    print(f"Files by symbol:")
    for symbol in summary_df['symbol'].unique():
        count = len(summary_df[summary_df['symbol'] == symbol])
        print(f"  {symbol}: {count} files")
    
    print(f"\nFiles by timeframe:")
    for tf in summary_df['timeframe'].unique():
        count = len(summary_df[summary_df['timeframe'] == tf])
        print(f"  {tf}: {count} files")
    
    # Close MT5
    mt5.shutdown()
    
    print(f"\n=== Export Complete ===")
    print(f"All data exported to: data/real_mt5_2025/")
    print(f"You can now use these CSV files to develop your own strategies!")

if __name__ == "__main__":
    export_mt5_data_2025()
