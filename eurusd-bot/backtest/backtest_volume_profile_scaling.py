#!/usr/bin/env python3
"""
Backtest Volume Profile Scaling Strategy
- Lệnh 1: 0.05 lot market order
- Lệnh 2: 0.05 lot limit order (nếu có cơ hội)
- Cùng SL 30 pip
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

# Import scaling strategy
from strategies.volume_profile_scaling import build_volume_profile_scaling_signal

class VolumeProfileScalingBacktest:
    def __init__(self):
        self.initial_balance = 10000.0
        self.balance = self.initial_balance
        self.equity = self.initial_balance
        self.trades = []
        self.equity_curve = []
        self.open_positions = {}  # Track multiple positions per signal
        self.next_ticket = 1
        
    def resample_data(self, df, timeframe):
        """Resample data to target timeframe"""
        if timeframe == "M1":
            return df.copy()
        
        resample_map = {
            "M5": "5min", "M15": "15min", "M30": "30min",
            "H1": "h", "H4": "4H", "D1": "D", "W1": "W", "MN1": "MS"
        }
        pd_timeframe = resample_map.get(timeframe, timeframe)
        
        df_resampled = df.set_index("datetime").resample(pd_timeframe).agg({
            "Open": "first",
            "High": "max",
            "Low": "min",
            "Close": "last",
            "Volume": "sum"
        }).dropna().reset_index()
        
        return df_resampled.rename(columns={
            "Open": "open",
            "High": "high", 
            "Low": "low",
            "Close": "close",
            "Volume": "tick_volume"
        })
    
    def open_position(self, direction, volume, entry_price, sl, tp, comment=""):
        """Open a position"""
        ticket = self.next_ticket
        self.next_ticket += 1
        
        self.open_positions[ticket] = {
            "ticket": ticket,
            "direction": direction,
            "volume": volume,
            "entry_price": entry_price,
            "sl": sl,
            "tp": tp,
            "comment": comment,
            "open_time": self.current_time
        }
        
        return ticket
    
    def close_position(self, ticket, close_price, reason="manual"):
        """Close a position"""
        if ticket not in self.open_positions:
            return False
        
        pos = self.open_positions.pop(ticket)
        
        # Calculate profit
        if pos["direction"] == "long":
            profit = (close_price - pos["entry_price"]) * pos["volume"] * 100000
        else:
            profit = (pos["entry_price"] - close_price) * pos["volume"] * 100000
        
        # Update balance
        self.balance += profit
        self.equity = self.balance
        
        # Record trade
        trade = {
            "ticket": ticket,
            "direction": pos["direction"],
            "volume": pos["volume"],
            "entry_price": pos["entry_price"],
            "close_price": close_price,
            "sl": pos["sl"],
            "tp": pos["tp"],
            "profit": profit,
            "open_time": pos["open_time"],
            "close_time": self.current_time,
            "reason": reason,
            "comment": pos["comment"]
        }
        
        self.trades.append(trade)
        return True
    
    def check_sl_tp(self, current_bar):
        """Check SL/TP for all open positions"""
        positions_to_close = []
        
        for ticket, pos in self.open_positions.items():
            if pos["direction"] == "long":
                # Check SL
                if current_bar['low'] <= pos["sl"]:
                    positions_to_close.append((ticket, pos["sl"], "SL"))
                # Check TP
                elif current_bar['high'] >= pos["tp"]:
                    positions_to_close.append((ticket, pos["tp"], "TP"))
            else:  # short
                # Check SL
                if current_bar['high'] >= pos["sl"]:
                    positions_to_close.append((ticket, pos["sl"], "SL"))
                # Check TP
                elif current_bar['low'] <= pos["tp"]:
                    positions_to_close.append((ticket, pos["tp"], "TP"))
        
        # Close positions
        for ticket, close_price, reason in positions_to_close:
            self.close_position(ticket, close_price, reason)
    
    def check_limit_orders(self, current_bar, signal):
        """Check if limit orders should be triggered"""
        if not signal or "scaling_plan" not in signal:
            return
        
        # Only check limit orders if we don't already have 2 positions
        if len(self.open_positions) >= 2:
            return
        
        for entry in signal["scaling_plan"]:
            if entry["entry_type"] == "limit":
                limit_price = entry["price"]
                direction = signal["signal"]
                order_id = entry["order_id"]
                
                # Check if this limit order was already triggered
                already_triggered = any(
                    pos["comment"] == f"limit_{order_id}" 
                    for pos in self.open_positions.values()
                )
                
                if already_triggered:
                    continue
                
                # Check if limit order should trigger
                triggered = False
                if direction == "long" and current_bar['low'] <= limit_price <= current_bar['high']:
                    triggered = True
                elif direction == "short" and current_bar['low'] <= limit_price <= current_bar['high']:
                    triggered = True
                
                if triggered:
                    # Open limit order as market position
                    ticket = self.open_position(
                        direction=direction,
                        volume=entry["volume"],
                        entry_price=limit_price,
                        sl=entry["stop_loss"],
                        tp=entry["take_profit"],
                        comment=f"limit_{order_id}"
                    )
                    print(f"  [LIMIT] Triggered order {order_id}: {direction} {entry['volume']} at {limit_price:.5f}")
                    break  # Only trigger one limit order per bar
    
    def run_backtest(self, data_file):
        """Run backtest on data file"""
        print(f"Running Volume Profile Scaling backtest...")
        print(f"Data file: {data_file}")
        
        # Load data
        df = pd.read_csv(data_file, parse_dates=["datetime"])
        print(f"Loaded {len(df)} bars")
        
        # Resample to H1
        df_h1 = self.resample_data(df, "H1")
        print(f"Resampled to {len(df_h1)} H1 bars")
        
        # Configuration
        config = {
            "profile_lookback": 100,
            "bin_size": 0.0005,
            "ema_period": 200,
            "sl_distance": 0.003,  # 30 pip
            "min_rr": 1.5,
            "account_balance": self.initial_balance
        }
        
        # Backtest loop
        min_bars = max(config["ema_period"], config["profile_lookback"]) + 10
        
        print(f"Backtesting {len(df_h1)} bars from {df_h1['datetime'].iloc[0]} to {df_h1['datetime'].iloc[-1]}")
        
        for i in range(min_bars, len(df_h1)):
            current_bar = df_h1.iloc[i]
            self.current_time = current_bar['datetime']
            
            # Check SL/TP for existing positions
            self.check_sl_tp(current_bar)
            
            # Skip if we have open positions (no new signals)
            if self.open_positions:
                # Check for limit order triggers
                if hasattr(self, 'last_signal'):
                    self.check_limit_orders(current_bar, self.last_signal)
                continue
            
            # Get data up to current bar
            df_slice = df_h1.iloc[:i+1].copy()
            
            # Generate signal
            signal = build_volume_profile_scaling_signal(df_slice, config)
            
            if signal:
                print(f"Trade: {signal['signal']} at {signal['entry_price']:.5f} -> SL ({signal['sl_distance']:.2f})")
                
                # Execute scaling plan
                for entry in signal["scaling_plan"]:
                    if entry["entry_type"] == "market":
                        # Market order - execute immediately
                        ticket = self.open_position(
                            direction=signal["signal"],
                            volume=entry["volume"],
                            entry_price=entry["price"],
                            sl=entry["stop_loss"],
                            tp=entry["take_profit"],
                            comment=f"market_{entry['order_id']}"
                        )
                        print(f"  [MARKET] Order {entry['order_id']}: {signal['signal']} {entry['volume']} at {entry['price']:.5f}")
                
                # Store signal for limit order checking
                self.last_signal = signal
            
            # Record equity
            self.equity_curve.append({
                "time": self.current_time,
                "balance": self.balance,
                "equity": self.equity
            })
        
        print(f"\nBacktest completed!")
        print(f"Total trades: {len(self.trades)}")
        print(f"Final balance: ${self.balance:.2f}")
        print(f"Total return: {((self.balance - self.initial_balance) / self.initial_balance * 100):.2f}%")
        
        return self.trades, self.equity_curve
    
    def analyze_results(self):
        """Analyze backtest results"""
        if not self.trades:
            return {
                "total_trades": 0,
                "win_rate": 0,
                "total_profit": 0,
                "final_return": 0,
                "max_drawdown": 0
            }
        
        df_trades = pd.DataFrame(self.trades)
        
        # Basic stats
        total_trades = len(df_trades)
        winning_trades = len(df_trades[df_trades['profit'] > 0])
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        
        total_profit = df_trades['profit'].sum()
        final_return = (total_profit / self.initial_balance * 100)
        
        # Max drawdown
        df_equity = pd.DataFrame(self.equity_curve)
        if not df_equity.empty:
            df_equity['peak'] = df_equity['balance'].cummax()
            df_equity['drawdown'] = (df_equity['balance'] - df_equity['peak']) / df_equity['peak'] * 100
            max_drawdown = df_equity['drawdown'].min()
        else:
            max_drawdown = 0
        
        # Additional stats
        avg_win = df_trades[df_trades['profit'] > 0]['profit'].mean() if winning_trades > 0 else 0
        avg_loss = df_trades[df_trades['profit'] <= 0]['profit'].mean() if total_trades > winning_trades else 0
        max_win = df_trades['profit'].max()
        max_loss = df_trades['profit'].min()
        
        results = {
            "total_trades": total_trades,
            "winning_trades": winning_trades,
            "losing_trades": total_trades - winning_trades,
            "win_rate": win_rate,
            "total_profit": total_profit,
            "final_return": final_return,
            "max_drawdown": max_drawdown,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "max_win": max_win,
            "max_loss": max_loss,
            "final_balance": self.balance
        }
        
        print("\n" + "="*50)
        print("BACKTEST RESULTS ANALYSIS")
        print("="*50)
        print(f"Total Trades: {total_trades}")
        print(f"Winning Trades: {winning_trades} ({win_rate:.1f}%)")
        print(f"Losing Trades: {total_trades - winning_trades}")
        print(f"Total Profit: ${total_profit:.2f}")
        print(f"Average Win: ${avg_win:.2f}")
        print(f"Average Loss: ${avg_loss:.2f}")
        print(f"Max Profit: ${max_win:.2f}")
        print(f"Max Loss: ${max_loss:.2f}")
        print(f"Max Drawdown: {max_drawdown:.2f}%")
        print(f"Final Balance: ${self.balance:.2f}")
        print(f"Total Return: {final_return:.2f}%")
        
        return results
    
    def save_results(self):
        """Save backtest results to CSV"""
        output_dir = ROOT / "backtest" / "results"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Save trades
        if self.trades:
            df_trades = pd.DataFrame(self.trades)
            trades_file = output_dir / "volume_profile_scaling_trades.csv"
            df_trades.to_csv(trades_file, index=False)
            print(f"Trades saved to: {trades_file}")
        
        # Save equity curve
        if self.equity_curve:
            df_equity = pd.DataFrame(self.equity_curve)
            equity_file = output_dir / "volume_profile_scaling_equity.csv"
            df_equity.to_csv(equity_file, index=False)
            print(f"Equity curve saved to: {equity_file}")

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Backtest Volume Profile Scaling Strategy")
    parser.add_argument("--data", required=True, help="Path to CSV data file")
    
    args = parser.parse_args()
    
    # Run backtest
    backtest = VolumeProfileScalingBacktest()
    trades, equity = backtest.run_backtest(args.data)
    
    # Analyze results
    results = backtest.analyze_results()
    
    # Save results
    backtest.save_results()
    
    return results

if __name__ == "__main__":
    main()
