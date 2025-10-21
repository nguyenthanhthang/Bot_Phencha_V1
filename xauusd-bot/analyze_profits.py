import pandas as pd
import numpy as np

def analyze_strategy_profits():
    print("=== MULTI-TIMEFRAME STRATEGY ANALYSIS ===")
    try:
        mtf_trades = pd.read_csv('exec/trades_mtf_m15.csv')
        print(f"Total trades: {len(mtf_trades)}")
        print(f"Win rate: {(mtf_trades['Return %'] > 0).mean():.2%}")
        print(f"Average return: {mtf_trades['Return %'].mean():.3f}%")
        print(f"Best trade: {mtf_trades['Return %'].max():.3f}%")
        print(f"Worst trade: {mtf_trades['Return %'].min():.3f}%")
        
        # Calculate total profit assuming 1 lot per trade
        total_profit_mtf = mtf_trades['Return %'].sum()
        print(f"Total profit (1 lot): {total_profit_mtf:.2f}%")
        
        # DCA analysis
        dca_trades = mtf_trades[mtf_trades['Entries'] > 1]
        print(f"DCA trades: {len(dca_trades)} ({len(dca_trades)/len(mtf_trades)*100:.1f}%)")
        if len(dca_trades) > 0:
            print(f"DCA win rate: {(dca_trades['Return %'] > 0).mean():.2%}")
            print(f"DCA avg return: {dca_trades['Return %'].mean():.3f}%")
        
        # Partial TP analysis
        tp_hit_trades = mtf_trades[mtf_trades['TP_half_hit'] == True]
        print(f"Partial TP hit: {len(tp_hit_trades)} ({len(tp_hit_trades)/len(mtf_trades)*100:.1f}%)")
        if len(tp_hit_trades) > 0:
            print(f"Partial TP win rate: {(tp_hit_trades['Return %'] > 0).mean():.2%}")
            print(f"Partial TP avg return: {tp_hit_trades['Return %'].mean():.3f}%")
        
    except Exception as e:
        print(f"Error loading MTF trades: {e}")
    
    print("\n=== M5 SCALP STRATEGY ANALYSIS ===")
    try:
        scalp_trades = pd.read_csv('exec/trades_m5_scalp.csv')
        print(f"Total trades: {len(scalp_trades)}")
        print(f"Win rate: {(scalp_trades['Return %'] > 0).mean():.2%}")
        print(f"Average return: {scalp_trades['Return %'].mean():.3f}%")
        print(f"Best trade: {scalp_trades['Return %'].max():.3f}%")
        print(f"Worst trade: {scalp_trades['Return %'].min():.3f}%")
        
        # Calculate total profit
        total_profit_scalp = scalp_trades['Return %'].sum()
        print(f"Total profit (1 lot): {total_profit_scalp:.2f}%")
        
        # Daily analysis
        scalp_trades['Date'] = pd.to_datetime(scalp_trades['Entry']).dt.date
        daily_profit = scalp_trades.groupby('Date')['Return %'].sum()
        print(f"Best day: {daily_profit.max():.2f}%")
        print(f"Worst day: {daily_profit.min():.2f}%")
        print(f"Average daily profit: {daily_profit.mean():.2f}%")
        
    except Exception as e:
        print(f"Error loading scalp trades: {e}")
    
    print("\n=== COMBINED STRATEGY ANALYSIS ===")
    try:
        # Calculate combined profit
        mtf_profit = mtf_trades['Return %'].sum()
        scalp_profit = scalp_trades['Return %'].sum()
        combined_profit = mtf_profit + scalp_profit
        
        print(f"MTF Strategy profit: {mtf_profit:.2f}%")
        print(f"Scalp Strategy profit: {scalp_profit:.2f}%")
        print(f"Combined profit: {combined_profit:.2f}%")
        
        # Risk analysis
        mtf_std = mtf_trades['Return %'].std()
        scalp_std = scalp_trades['Return %'].std()
        print(f"MTF volatility: {mtf_std:.2f}%")
        print(f"Scalp volatility: {scalp_std:.2f}%")
        
        # Sharpe-like ratio (return/volatility)
        if mtf_std > 0:
            mtf_sharpe = mtf_trades['Return %'].mean() / mtf_std
            print(f"MTF Sharpe ratio: {mtf_sharpe:.2f}")
        
        if scalp_std > 0:
            scalp_sharpe = scalp_trades['Return %'].mean() / scalp_std
            print(f"Scalp Sharpe ratio: {scalp_sharpe:.2f}")
            
    except Exception as e:
        print(f"Error in combined analysis: {e}")

if __name__ == "__main__":
    analyze_strategy_profits()
