#!/usr/bin/env python3
"""
Compare backtest results between sample data and real MT5 data
"""
import sys
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

from backtest.backtest_volume_profile import VolumeProfileBacktest
from backtest.run_backtest import create_sample_data

def run_comparison():
    """Run backtest comparison between sample and real data"""
    print("="*70)
    print("VOLUME PROFILE STRATEGY - BACKTEST COMPARISON")
    print("="*70)
    
    results = {}
    
    # 1. Sample Data Backtest
    print("\n1. Running backtest on SAMPLE DATA...")
    print("-" * 50)
    
    sample_file = create_sample_data()
    backtest_sample = VolumeProfileBacktest()
    
    try:
        trades_sample, equity_sample = backtest_sample.run_backtest(str(sample_file))
        results_sample = backtest_sample.analyze_results()
        results["Sample Data"] = results_sample
        print("[OK] Sample data backtest completed")
    except Exception as e:
        print(f"[FAIL] Sample data backtest failed: {e}")
        results["Sample Data"] = None
    
    # 2. Real Data Backtest
    print("\n2. Running backtest on REAL MT5 DATA...")
    print("-" * 50)
    
    real_file = ROOT / "backtest" / "data" / "eurusd_real_h1.csv"
    if not real_file.exists():
        print("[FAIL] Real data file not found. Please run export first.")
        return
    
    backtest_real = VolumeProfileBacktest()
    
    try:
        trades_real, equity_real = backtest_real.run_backtest(str(real_file))
        results_real = backtest_real.analyze_results()
        results["Real Data"] = results_real
        print("[OK] Real data backtest completed")
    except Exception as e:
        print(f"[FAIL] Real data backtest failed: {e}")
        results["Real Data"] = None
    
    # 3. Comparison Analysis
    print("\n3. COMPARISON ANALYSIS")
    print("="*70)
    
    if results["Sample Data"] and results["Real Data"]:
        sample = results["Sample Data"]
        real = results["Real Data"]
        
        print(f"{'Metric':<25} {'Sample Data':<15} {'Real Data':<15} {'Difference':<15}")
        print("-" * 70)
        
        # Total Trades
        print(f"{'Total Trades':<25} {sample['total_trades']:<15} {real['total_trades']:<15} {real['total_trades'] - sample['total_trades']:<15}")
        
        # Win Rate
        print(f"{'Win Rate (%)':<25} {sample['win_rate']:<15.1f} {real['win_rate']:<15.1f} {real['win_rate'] - sample['win_rate']:<15.1f}")
        
        # Total Return
        print(f"{'Total Return (%)':<25} {sample['final_return']:<15.2f} {real['final_return']:<15.2f} {real['final_return'] - sample['final_return']:<15.2f}")
        
        # Max Drawdown
        print(f"{'Max Drawdown (%)':<25} {sample['max_drawdown']:<15.2f} {real['max_drawdown']:<15.2f} {real['max_drawdown'] - sample['max_drawdown']:<15.2f}")
        
        # Total Profit
        print(f"{'Total Profit ($)':<25} {sample['total_profit']:<15.2f} {real['total_profit']:<15.2f} {real['total_profit'] - sample['total_profit']:<15.2f}")
        
        print("\n" + "="*70)
        print("ANALYSIS SUMMARY")
        print("="*70)
        
        # Performance comparison
        if real['final_return'] > sample['final_return']:
            print("[BETTER] Real data shows BETTER performance than sample data")
        elif real['final_return'] < sample['final_return']:
            print("[WORSE] Real data shows WORSE performance than sample data")
        else:
            print("[SIMILAR] Real data shows SIMILAR performance to sample data")
        
        # Risk comparison
        if real['max_drawdown'] < sample['max_drawdown']:
            print("[LOWER RISK] Real data shows LOWER risk (drawdown) than sample data")
        elif real['max_drawdown'] > sample['max_drawdown']:
            print("[HIGHER RISK] Real data shows HIGHER risk (drawdown) than sample data")
        else:
            print("[SIMILAR RISK] Real data shows SIMILAR risk to sample data")
        
        # Win rate comparison
        if real['win_rate'] > sample['win_rate']:
            print("[HIGHER WR] Real data shows HIGHER win rate than sample data")
        elif real['win_rate'] < sample['win_rate']:
            print("[LOWER WR] Real data shows LOWER win rate than sample data")
        else:
            print("[SIMILAR WR] Real data shows SIMILAR win rate to sample data")
        
        # Trade frequency
        if real['total_trades'] > sample['total_trades']:
            print(f"[MORE TRADES] Real data shows MORE trading opportunities ({real['total_trades']} vs {sample['total_trades']})")
        elif real['total_trades'] < sample['total_trades']:
            print(f"[FEWER TRADES] Real data shows FEWER trading opportunities ({real['total_trades']} vs {sample['total_trades']})")
        else:
            print("[SIMILAR FREQ] Real data shows SIMILAR trading frequency to sample data")
    
    else:
        print("[FAIL] Cannot compare - one or both backtests failed")
    
    # 4. Save comparison results
    print("\n4. Saving comparison results...")
    save_comparison_results(results)
    
    return results

def save_comparison_results(results):
    """Save comparison results to CSV"""
    output_dir = ROOT / "backtest" / "results"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Create comparison DataFrame
    comparison_data = []
    for data_type, result in results.items():
        if result:
            comparison_data.append({
                "Data Type": data_type,
                "Total Trades": result["total_trades"],
                "Win Rate (%)": result["win_rate"],
                "Total Return (%)": result["final_return"],
                "Max Drawdown (%)": result["max_drawdown"],
                "Total Profit ($)": result["total_profit"]
            })
    
    if comparison_data:
        df_comparison = pd.DataFrame(comparison_data)
        comparison_file = output_dir / "backtest_comparison.csv"
        df_comparison.to_csv(comparison_file, index=False)
        print(f"[OK] Comparison results saved to: {comparison_file}")
        
        # Print summary table
        print("\nComparison Summary:")
        print(df_comparison.to_string(index=False))

def analyze_trade_patterns():
    """Analyze trade patterns from real data"""
    print("\n5. TRADE PATTERN ANALYSIS")
    print("="*70)
    
    trades_file = ROOT / "backtest" / "results" / "volume_profile_trades.csv"
    if not trades_file.exists():
        print("[FAIL] Trades file not found")
        return
    
    df_trades = pd.read_csv(trades_file)
    df_trades['entry_time'] = pd.to_datetime(df_trades['entry_time'])
    
    # Time-based analysis
    df_trades['hour'] = df_trades['entry_time'].dt.hour
    df_trades['day_of_week'] = df_trades['entry_time'].dt.day_name()
    
    print("Trade Distribution by Hour:")
    hourly_trades = df_trades.groupby('hour').size()
    print(hourly_trades)
    
    print("\nTrade Distribution by Day of Week:")
    daily_trades = df_trades.groupby('day_of_week').size()
    print(daily_trades)
    
    print("\nWin Rate by Hour:")
    hourly_winrate = df_trades.groupby('hour').apply(
        lambda x: (x['profit'] > 0).sum() / len(x) * 100
    )
    print(hourly_winrate)
    
    print("\nAverage Profit by Hour:")
    hourly_profit = df_trades.groupby('hour')['profit'].mean()
    print(hourly_profit)

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Compare Volume Profile backtest results")
    parser.add_argument("--analyze", action="store_true", help="Analyze trade patterns")
    
    args = parser.parse_args()
    
    # Run comparison
    results = run_comparison()
    
    # Analyze trade patterns if requested
    if args.analyze:
        analyze_trade_patterns()
    
    return results

if __name__ == "__main__":
    main()
