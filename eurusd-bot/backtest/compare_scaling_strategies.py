#!/usr/bin/env python3
"""
Compare Volume Profile strategies: Original vs Scaling
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

from backtest.backtest_volume_profile import VolumeProfileBacktest
from backtest.backtest_volume_profile_scaling import VolumeProfileScalingBacktest
from backtest.run_backtest import create_sample_data

def run_comparison():
    """Run comparison between original and scaling strategies"""
    print("="*70)
    print("VOLUME PROFILE STRATEGIES COMPARISON")
    print("="*70)
    
    # Use real data
    data_file = ROOT / "backtest" / "data" / "eurusd_real_h1.csv"
    
    if not data_file.exists():
        print(f"Error: Data file not found at {data_file}")
        return
    
    results = {}
    
    # 1. Original Strategy
    print("\n1. Running ORIGINAL Volume Profile Strategy...")
    print("-" * 50)
    
    backtest_original = VolumeProfileBacktest()
    try:
        trades_original, equity_original = backtest_original.run_backtest(str(data_file))
        results_original = backtest_original.analyze_results()
        results["original"] = results_original
        print("[OK] Original strategy completed")
    except Exception as e:
        print(f"[FAIL] Original strategy failed: {e}")
        return
    
    # 2. Scaling Strategy
    print("\n2. Running SCALING Volume Profile Strategy...")
    print("-" * 50)
    
    backtest_scaling = VolumeProfileScalingBacktest()
    try:
        trades_scaling, equity_scaling = backtest_scaling.run_backtest(str(data_file))
        results_scaling = backtest_scaling.analyze_results()
        results["scaling"] = results_scaling
        print("[OK] Scaling strategy completed")
    except Exception as e:
        print(f"[FAIL] Scaling strategy failed: {e}")
        return
    
    # 3. Comparison Analysis
    print("\n3. COMPARISON ANALYSIS")
    print("="*70)
    
    original = results["original"]
    scaling = results["scaling"]
    
    print(f"{'Metric':<25} {'Original':<15} {'Scaling':<15} {'Difference':<15}")
    print("-" * 70)
    
    # Total trades
    print(f"{'Total Trades':<25} {original['total_trades']:<15} {scaling['total_trades']:<15} {scaling['total_trades'] - original['total_trades']:<15}")
    
    # Win rate
    print(f"{'Win Rate (%)':<25} {original['win_rate']:<15.1f} {scaling['win_rate']:<15.1f} {scaling['win_rate'] - original['win_rate']:<15.1f}")
    
    # Total return
    print(f"{'Total Return (%)':<25} {original['final_return']:<15.2f} {scaling['final_return']:<15.2f} {scaling['final_return'] - original['final_return']:<15.2f}")
    
    # Total profit
    print(f"{'Total Profit ($)':<25} {original['total_profit']:<15.2f} {scaling['total_profit']:<15.2f} {scaling['total_profit'] - original['total_profit']:<15.2f}")
    
    # Max drawdown
    print(f"{'Max Drawdown (%)':<25} {original['max_drawdown']:<15.2f} {scaling['max_drawdown']:<15.2f} {scaling['max_drawdown'] - original['max_drawdown']:<15.2f}")
    
    # Average win
    avg_win_orig = original.get('avg_win', 0)
    avg_win_scal = scaling.get('avg_win', 0)
    print(f"{'Average Win ($)':<25} {avg_win_orig:<15.2f} {avg_win_scal:<15.2f} {avg_win_scal - avg_win_orig:<15.2f}")
    
    # Average loss
    avg_loss_orig = original.get('avg_loss', 0)
    avg_loss_scal = scaling.get('avg_loss', 0)
    print(f"{'Average Loss ($)':<25} {avg_loss_orig:<15.2f} {avg_loss_scal:<15.2f} {avg_loss_scal - avg_loss_orig:<15.2f}")
    
    # Max win
    max_win_orig = original.get('max_win', 0)
    max_win_scal = scaling.get('max_win', 0)
    print(f"{'Max Win ($)':<25} {max_win_orig:<15.2f} {max_win_scal:<15.2f} {max_win_scal - max_win_orig:<15.2f}")
    
    # Max loss
    max_loss_orig = original.get('max_loss', 0)
    max_loss_scal = scaling.get('max_loss', 0)
    print(f"{'Max Loss ($)':<25} {max_loss_orig:<15.2f} {max_loss_scal:<15.2f} {max_loss_scal - max_loss_orig:<15.2f}")
    
    # Final balance
    final_bal_orig = original.get('final_balance', 0)
    final_bal_scal = scaling.get('final_balance', 0)
    print(f"{'Final Balance ($)':<25} {final_bal_orig:<15.2f} {final_bal_scal:<15.2f} {final_bal_scal - final_bal_orig:<15.2f}")
    
    print("\n" + "="*70)
    print("STRATEGY RECOMMENDATION")
    print("="*70)
    
    # Performance comparison
    if scaling['final_return'] > original['final_return']:
        print("[BETTER] Scaling strategy shows BETTER performance than original")
    elif scaling['final_return'] < original['final_return']:
        print("[WORSE] Scaling strategy shows WORSE performance than original")
    else:
        print("[SIMILAR] Scaling strategy shows SIMILAR performance to original")
    
    # Risk comparison
    if scaling['max_drawdown'] < original['max_drawdown']:
        print("[BETTER] Scaling strategy shows LOWER risk (drawdown) than original")
    elif scaling['max_drawdown'] > original['max_drawdown']:
        print("[WORSE] Scaling strategy shows HIGHER risk (drawdown) than original")
    else:
        print("[SIMILAR] Scaling strategy shows SIMILAR risk to original")
    
    # Win rate comparison
    if scaling['win_rate'] > original['win_rate']:
        print("[BETTER] Scaling strategy shows HIGHER win rate than original")
    elif scaling['win_rate'] < original['win_rate']:
        print("[WORSE] Scaling strategy shows LOWER win rate than original")
    else:
        print("[SIMILAR] Scaling strategy shows SIMILAR win rate to original")
    
    # Trade frequency comparison
    if scaling['total_trades'] > original['total_trades']:
        print("[MORE] Scaling strategy generates MORE trades than original")
    elif scaling['total_trades'] < original['total_trades']:
        print("[LESS] Scaling strategy generates FEWER trades than original")
    else:
        print("[SAME] Scaling strategy generates SAME number of trades as original")
    
    print("\n" + "="*70)
    print("SCALING STRATEGY ANALYSIS")
    print("="*70)
    
    # Calculate scaling effectiveness
    scaling_trades_df = pd.DataFrame(trades_scaling)
    if not scaling_trades_df.empty:
        market_trades = scaling_trades_df[scaling_trades_df['comment'].str.contains('market', na=False)]
        limit_trades = scaling_trades_df[scaling_trades_df['comment'].str.contains('limit', na=False)]
        
        print(f"Market Orders: {len(market_trades)} trades")
        print(f"Limit Orders: {len(limit_trades)} trades")
        print(f"Scaling Success Rate: {len(limit_trades) / len(market_trades) * 100:.1f}%")
        
        if len(market_trades) > 0 and len(limit_trades) > 0:
            market_avg_profit = market_trades['profit'].mean()
            limit_avg_profit = limit_trades['profit'].mean()
            print(f"Market Orders Avg Profit: ${market_avg_profit:.2f}")
            print(f"Limit Orders Avg Profit: ${limit_avg_profit:.2f}")
            
            if limit_avg_profit > market_avg_profit:
                print("[BETTER] Limit orders are MORE profitable than market orders")
            elif limit_avg_profit < market_avg_profit:
                print("[WORSE] Limit orders are LESS profitable than market orders")
            else:
                print("[SIMILAR] Limit orders have SIMILAR profitability to market orders")
    
    print("\n" + "="*70)
    print("FINAL RECOMMENDATION")
    print("="*70)
    
    # Overall recommendation
    if scaling['final_return'] > original['final_return'] and scaling['max_drawdown'] <= original['max_drawdown']:
        print("[RECOMMEND] Use SCALING strategy")
        print("   - Better returns with same or lower risk")
    elif scaling['final_return'] > original['final_return'] and scaling['max_drawdown'] > original['max_drawdown']:
        print("[CONSIDER] Use SCALING strategy with caution")
        print("   - Better returns but higher risk")
    elif scaling['final_return'] < original['final_return'] and scaling['max_drawdown'] < original['max_drawdown']:
        print("[CONSIDER] Use ORIGINAL strategy")
        print("   - Lower returns but lower risk")
    else:
        print("[RECOMMEND] Use ORIGINAL strategy")
        print("   - Better risk-adjusted returns")
    
    # Save comparison results
    metrics = list(original.keys())
    original_values = [original.get(k, 0) for k in metrics]
    scaling_values = [scaling.get(k, 0) for k in metrics]
    differences = [scaling.get(k, 0) - original.get(k, 0) for k in metrics]
    
    comparison_data = {
        "metric": metrics,
        "original": original_values,
        "scaling": scaling_values,
        "difference": differences
    }
    
    comparison_df = pd.DataFrame(comparison_data)
    output_file = ROOT / "backtest" / "results" / "strategy_comparison.csv"
    comparison_df.to_csv(output_file, index=False)
    print(f"\nComparison results saved to: {output_file}")

if __name__ == "__main__":
    run_comparison()
