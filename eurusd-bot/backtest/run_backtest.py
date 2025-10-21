#!/usr/bin/env python3
"""
Main backtest runner for Volume Profile Strategy
Combines data export, backtest execution, and analysis
"""
import sys
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import argparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

from backtest.export_mt5_data import export_eurusd_data
from backtest.backtest_volume_profile import VolumeProfileBacktest

def create_sample_data():
    """Create sample data for testing if MT5 is not available"""
    print("Creating sample EURUSD data for testing...")
    
    # Generate sample data
    dates = pd.date_range('2024-01-01', periods=8760, freq='h')  # 1 year of hourly data
    
    # Simulate EURUSD price movement
    np.random.seed(42)
    base_price = 1.1000
    prices = []
    
    for i in range(len(dates)):
        # Create realistic price movement
        trend = 0.00001 * np.sin(i * 0.01)  # Long-term trend
        noise = np.random.normal(0, 0.0005)  # Random walk
        price_change = trend + noise
        
        if i == 0:
            close = base_price
        else:
            close = prices[-1]['Close'] + price_change
        
        # Create OHLC
        high = close + abs(np.random.normal(0, 0.0003))
        low = close - abs(np.random.normal(0, 0.0003))
        open_price = close + np.random.normal(0, 0.0002)
        
        # Create volume
        volume = np.random.randint(100, 1000)
        
        prices.append({
            'datetime': dates[i],
            'Open': open_price,
            'High': high,
            'Low': low,
            'Close': close,
            'Volume': volume
        })
    
    df = pd.DataFrame(prices)
    
    # Save sample data
    data_dir = ROOT / "backtest" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    
    sample_file = data_dir / "eurusd_sample.csv"
    df.to_csv(sample_file, index=False)
    
    print(f"Sample data created: {sample_file}")
    print(f"Data range: {df['datetime'].min()} to {df['datetime'].max()}")
    print(f"Price range: {df['Low'].min():.5f} - {df['High'].max():.5f}")
    
    return sample_file

def run_complete_backtest(data_source="sample", days=365, plot=True):
    """Run complete backtest workflow"""
    print("="*60)
    print("VOLUME PROFILE STRATEGY BACKTEST")
    print("="*60)
    
    data_file = None
    
    # Step 1: Get data
    if data_source == "mt5":
        print("\n1. Exporting data from MT5...")
        data_file = ROOT / "backtest" / "data" / "eurusd_backtest.csv"
        if export_eurusd_data(days=days, output_file="eurusd_backtest.csv"):
            print("[OK] Data exported successfully")
        else:
            print("[FAIL] Failed to export data from MT5")
            return None
    else:
        print("\n1. Using sample data...")
        data_file = create_sample_data()
        print("[OK] Sample data created")
    
    # Step 2: Run backtest
    print(f"\n2. Running backtest on {data_file}...")
    backtest = VolumeProfileBacktest()
    
    try:
        trades, equity = backtest.run_backtest(str(data_file))
        print("[OK] Backtest completed successfully")
    except Exception as e:
        print(f"[FAIL] Backtest failed: {e}")
        return None
    
    # Step 3: Analyze results
    print("\n3. Analyzing results...")
    results = backtest.analyze_results()
    
    # Step 4: Plot results
    if plot:
        print("\n4. Generating plots...")
        try:
            backtest.plot_results()
            print("[OK] Plots generated successfully")
        except Exception as e:
            print(f"[WARNING] Plot generation failed: {e}")
    
    print("\n" + "="*60)
    print("BACKTEST COMPLETED")
    print("="*60)
    
    return results

def compare_strategies():
    """Compare different strategy configurations"""
    print("\nComparing different strategy configurations...")
    
    configs = [
        {"name": "Conservative", "risk_per_trade_pct": 0.005, "sl_distance": 0.0010},
        {"name": "Standard", "risk_per_trade_pct": 0.01, "sl_distance": 0.0008},
        {"name": "Aggressive", "risk_per_trade_pct": 0.02, "sl_distance": 0.0005}
    ]
    
    results = []
    
    for config in configs:
        print(f"\nTesting {config['name']} configuration...")
        
        # Create custom config
        backtest = VolumeProfileBacktest()
        backtest.config.update(config)
        
        # Run backtest
        data_file = create_sample_data()
        trades, equity = backtest.run_backtest(str(data_file))
        
        # Analyze
        result = backtest.analyze_results()
        result["config"] = config["name"]
        results.append(result)
    
    # Compare results
    print("\n" + "="*60)
    print("STRATEGY COMPARISON")
    print("="*60)
    
    for result in results:
        print(f"\n{result['config']}:")
        print(f"  Total Trades: {result['total_trades']}")
        print(f"  Win Rate: {result['win_rate']:.1f}%")
        print(f"  Total Return: {result['final_return']:.2f}%")
        print(f"  Max Drawdown: {result['max_drawdown']:.2f}%")
    
    return results

def main():
    """Main function"""
    parser = argparse.ArgumentParser(description="Volume Profile Strategy Backtest")
    parser.add_argument("--data", choices=["mt5", "sample"], default="sample", 
                       help="Data source: mt5 (from MetaTrader5) or sample (generated)")
    parser.add_argument("--days", type=int, default=365, help="Days of data to export (MT5 only)")
    parser.add_argument("--plot", action="store_true", default=True, help="Show plots")
    parser.add_argument("--compare", action="store_true", help="Compare different configurations")
    parser.add_argument("--config", default="config/volume_profile.yaml", help="Strategy config file")
    
    args = parser.parse_args()
    
    if args.compare:
        compare_strategies()
    else:
        results = run_complete_backtest(args.data, args.days, args.plot)
        
        if results:
            print(f"\nFinal Results:")
            print(f"Total Return: {results['final_return']:.2f}%")
            print(f"Max Drawdown: {results['max_drawdown']:.2f}%")
            print(f"Win Rate: {results['win_rate']:.1f}%")

if __name__ == "__main__":
    main()
