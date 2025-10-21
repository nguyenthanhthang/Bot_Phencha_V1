import pandas as pd
import numpy as np

def calculate_profits():
    print("=== PROFIT CALCULATION ANALYSIS ===\n")
    
    # Load data
    mtf_trades = pd.read_csv('exec/trades_mtf_m15.csv')
    scalp_trades = pd.read_csv('exec/trades_m5_scalp.csv')
    
    # Position sizing scenarios
    lot_sizes = [0.01, 0.1, 1.0]  # Micro, Mini, Standard lots
    lot_names = ["Micro (0.01)", "Mini (0.1)", "Standard (1.0)"]
    
    print("=== PROFIT SCENARIOS BY LOT SIZE ===\n")
    
    for i, lot_size in enumerate(lot_sizes):
        print(f"--- {lot_names[i]} LOT ---")
        
        # Multi-timeframe strategy
        mtf_profit_pct = mtf_trades['Return %'].sum()
        mtf_profit_usd = mtf_profit_pct * lot_size * 100000  # 1% = $1000 per standard lot
        
        print(f"Multi-Timeframe Strategy:")
        print(f"  - Total profit: {mtf_profit_pct:.2f}% (${mtf_profit_usd:,.0f})")
        print(f"  - Number of trades: {len(mtf_trades)}")
        print(f"  - Average profit per trade: {mtf_profit_pct/len(mtf_trades):.3f}% (${mtf_profit_usd/len(mtf_trades):,.0f})")
        
        # Scalp strategy
        scalp_profit_pct = scalp_trades['Return %'].sum()
        scalp_profit_usd = scalp_profit_pct * lot_size * 100000
        
        print(f"M5 Scalp Strategy:")
        print(f"  - Total profit: {scalp_profit_pct:.2f}% (${scalp_profit_usd:,.0f})")
        print(f"  - Number of trades: {len(scalp_trades)}")
        print(f"  - Average profit per trade: {scalp_profit_pct/len(scalp_trades):.3f}% (${scalp_profit_usd/len(scalp_trades):,.0f})")
        
        # Combined
        total_profit_pct = mtf_profit_pct + scalp_profit_pct
        total_profit_usd = mtf_profit_usd + scalp_profit_usd
        total_trades = len(mtf_trades) + len(scalp_trades)
        
        print(f"COMBINED TOTAL:")
        print(f"  - Total profit: {total_profit_pct:.2f}% (${total_profit_usd:,.0f})")
        print(f"  - Total trades: {total_trades}")
        print(f"  - Average profit per trade: {total_profit_pct/total_trades:.3f}% (${total_profit_usd/total_trades:,.0f})")
        print()
    
    print("=== DETAILED MULTI-TIMEFRAME ANALYSIS ===\n")
    
    # DCA analysis
    dca_trades = mtf_trades[mtf_trades['Entries'] > 1]
    single_trades = mtf_trades[mtf_trades['Entries'] == 1]
    
    print(f"DCA Trades ({len(dca_trades)} trades - {len(dca_trades)/len(mtf_trades)*100:.1f}%):")
    print(f"  - Win rate: {(dca_trades['Return %'] > 0).mean():.2%}")
    print(f"  - Average return: {dca_trades['Return %'].mean():.3f}%")
    print(f"  - Total profit: {dca_trades['Return %'].sum():.2f}%")
    
    print(f"\nSingle Entry Trades ({len(single_trades)} trades - {len(single_trades)/len(mtf_trades)*100:.1f}%):")
    print(f"  - Win rate: {(single_trades['Return %'] > 0).mean():.2%}")
    print(f"  - Average return: {single_trades['Return %'].mean():.3f}%")
    print(f"  - Total profit: {single_trades['Return %'].sum():.2f}%")
    
    # Partial TP analysis
    tp_hit = mtf_trades[mtf_trades['TP_half_hit'] == True]
    tp_miss = mtf_trades[mtf_trades['TP_half_hit'] == False]
    
    print(f"\nPartial TP Analysis:")
    print(f"  - TP hit: {len(tp_hit)} trades ({len(tp_hit)/len(mtf_trades)*100:.1f}%)")
    print(f"  - TP hit win rate: {(tp_hit['Return %'] > 0).mean():.2%}")
    print(f"  - TP hit avg return: {tp_hit['Return %'].mean():.3f}%")
    print(f"  - TP miss win rate: {(tp_miss['Return %'] > 0).mean():.2%}")
    print(f"  - TP miss avg return: {tp_miss['Return %'].mean():.3f}%")
    
    print("\n=== RISK ANALYSIS ===\n")
    
    # Risk metrics
    mtf_volatility = mtf_trades['Return %'].std()
    scalp_volatility = scalp_trades['Return %'].std()
    
    print(f"Volatility (Standard Deviation):")
    print(f"  - Multi-Timeframe: {mtf_volatility:.3f}%")
    print(f"  - M5 Scalp: {scalp_volatility:.3f}%")
    
    # Maximum drawdown
    mtf_cumulative = mtf_trades['Return %'].cumsum()
    mtf_running_max = mtf_cumulative.expanding().max()
    mtf_drawdown = mtf_cumulative - mtf_running_max
    mtf_max_dd = mtf_drawdown.min()
    
    scalp_cumulative = scalp_trades['Return %'].cumsum()
    scalp_running_max = scalp_cumulative.expanding().max()
    scalp_drawdown = scalp_cumulative - scalp_running_max
    scalp_max_dd = scalp_drawdown.min()
    
    print(f"\nMaximum Drawdown:")
    print(f"  - Multi-Timeframe: {mtf_max_dd:.2f}%")
    print(f"  - M5 Scalp: {scalp_max_dd:.2f}%")
    
    # Sharpe ratios
    mtf_sharpe = mtf_trades['Return %'].mean() / mtf_volatility if mtf_volatility > 0 else 0
    scalp_sharpe = scalp_trades['Return %'].mean() / scalp_volatility if scalp_volatility > 0 else 0
    
    print(f"\nSharpe Ratios:")
    print(f"  - Multi-Timeframe: {mtf_sharpe:.2f}")
    print(f"  - M5 Scalp: {scalp_sharpe:.2f}")

if __name__ == "__main__":
    calculate_profits()
