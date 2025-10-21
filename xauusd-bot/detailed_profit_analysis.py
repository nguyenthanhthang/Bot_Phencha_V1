import pandas as pd
import numpy as np

def calculate_detailed_profits():
    print("=== CHI TIẾT TÍNH TOÁN LỢI NHUẬN ===\n")
    
    # Load data
    mtf_trades = pd.read_csv('exec/trades_mtf_m15.csv')
    scalp_trades = pd.read_csv('exec/trades_m5_scalp.csv')
    
    # Position sizing scenarios
    lot_sizes = [0.01, 0.1, 1.0]  # Micro, Mini, Standard lots
    lot_names = ["Micro (0.01)", "Mini (0.1)", "Standard (1.0)"]
    
    print("=== KỊCH BẢN LỢI NHUẬN THEO LOT SIZE ===\n")
    
    for i, lot_size in enumerate(lot_sizes):
        print(f"--- {lot_names[i]} LOT ---")
        
        # Multi-timeframe strategy
        mtf_profit_pct = mtf_trades['Return %'].sum()
        mtf_profit_usd = mtf_profit_pct * lot_size * 100000  # 1% = $1000 per standard lot
        
        print(f"Multi-Timeframe Strategy:")
        print(f"  - Tổng lợi nhuận: {mtf_profit_pct:.2f}% ({mtf_profit_usd:,.0f} USD)")
        print(f"  - Số lệnh: {len(mtf_trades)}")
        print(f"  - Lợi nhuận trung bình/lệnh: {mtf_profit_pct/len(mtf_trades):.3f}% ({mtf_profit_usd/len(mtf_trades):,.0f} USD)")
        
        # Scalp strategy
        scalp_profit_pct = scalp_trades['Return %'].sum()
        scalp_profit_usd = scalp_profit_pct * lot_size * 100000
        
        print(f"M5 Scalp Strategy:")
        print(f"  - Tổng lợi nhuận: {scalp_profit_pct:.2f}% ({scalp_profit_usd:,.0f} USD)")
        print(f"  - Số lệnh: {len(scalp_trades)}")
        print(f"  - Lợi nhuận trung bình/lệnh: {scalp_profit_pct/len(scalp_trades):.3f}% ({scalp_profit_usd/len(scalp_trades):,.0f} USD)")
        
        # Combined
        total_profit_pct = mtf_profit_pct + scalp_profit_pct
        total_profit_usd = mtf_profit_usd + scalp_profit_usd
        total_trades = len(mtf_trades) + len(scalp_trades)
        
        print(f"TỔNG CỘNG:")
        print(f"  - Tổng lợi nhuận: {total_profit_pct:.2f}% ({total_profit_usd:,.0f} USD)")
        print(f"  - Tổng số lệnh: {total_trades}")
        print(f"  - Lợi nhuận trung bình/lệnh: {total_profit_pct/total_trades:.3f}% ({total_profit_usd/total_trades:,.0f} USD)")
        print()
    
    print("=== PHÂN TÍCH CHI TIẾT MULTI-TIMEFRAME ===\n")
    
    # DCA analysis
    dca_trades = mtf_trades[mtf_trades['Entries'] > 1]
    single_trades = mtf_trades[mtf_trades['Entries'] == 1]
    
    print(f"DCA Trades ({len(dca_trades)} lệnh - {len(dca_trades)/len(mtf_trades)*100:.1f}%):")
    print(f"  - Win rate: {(dca_trades['Return %'] > 0).mean():.2%}")
    print(f"  - Avg return: {dca_trades['Return %'].mean():.3f}%")
    print(f"  - Total profit: {dca_trades['Return %'].sum():.2f}%")
    
    print(f"\nSingle Entry Trades ({len(single_trades)} lệnh - {len(single_trades)/len(mtf_trades)*100:.1f}%):")
    print(f"  - Win rate: {(single_trades['Return %'] > 0).mean():.2%}")
    print(f"  - Avg return: {single_trades['Return %'].mean():.3f}%")
    print(f"  - Total profit: {single_trades['Return %'].sum():.2f}%")
    
    # Partial TP analysis
    tp_hit = mtf_trades[mtf_trades['TP_half_hit'] == True]
    tp_miss = mtf_trades[mtf_trades['TP_half_hit'] == False]
    
    print(f"\nPartial TP Analysis:")
    print(f"  - TP hit: {len(tp_hit)} lệnh ({len(tp_hit)/len(mtf_trades)*100:.1f}%)")
    print(f"  - TP hit win rate: {(tp_hit['Return %'] > 0).mean():.2%}")
    print(f"  - TP hit avg return: {tp_hit['Return %'].mean():.3f}%")
    print(f"  - TP miss win rate: {(tp_miss['Return %'] > 0).mean():.2%}")
    print(f"  - TP miss avg return: {tp_miss['Return %'].mean():.3f}%")
    
    print("\n=== PHÂN TÍCH RỦI RO ===\n")
    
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
    calculate_detailed_profits()
