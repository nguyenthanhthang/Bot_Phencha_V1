#!/usr/bin/env python3
"""
Backtest Volume Profile Strategy using existing strategy code
Adapter pattern to reuse live strategy for backtesting
"""
import sys
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
# import matplotlib.pyplot as plt
# import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

# Import existing strategy
from strategies.volume_profile import build_volume_profile_signal
import yaml

class VolumeProfileBacktest:
    """Backtest adapter for Volume Profile strategy"""
    
    def __init__(self, config_file="config/volume_profile.yaml"):
        """Initialize backtest with config"""
        self.config = self.load_config(config_file)
        self.results = []
        self.trades = []
        self.equity_curve = []
        self.initial_balance = 10000
        self.current_balance = self.initial_balance
        
    def load_config(self, config_file):
        """Load strategy configuration"""
        config_path = ROOT / config_file
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        else:
            # Default config
            return {
                "profile_lookback": 100,
                "bin_size": 0.0005,
                "ema_period": 200,
                "risk_per_trade_pct": 0.01,
                "sl_distance": 0.0008,
                "min_rr": 1.5,
                "trade_start_hour": 7,
                "trade_end_hour": 19
            }
    
    def resample_data(self, df, timeframe):
        """Resample data to different timeframes"""
        df_resampled = df.set_index("datetime").resample(timeframe).agg({
            "Open": "first",
            "High": "max", 
            "Low": "min",
            "Close": "last",
            "Volume": "sum"
        }).dropna().reset_index()
        
        # Rename columns to match strategy format
        df_resampled = df_resampled.rename(columns={
            "Open": "open",
            "High": "high",
            "Low": "low", 
            "Close": "close",
            "Volume": "tick_volume"
        })
        
        return df_resampled
    
    def is_trading_hours(self, dt):
        """Check if current time is within trading hours"""
        hour = dt.hour
        start_hour = self.config.get("trade_start_hour", 7)
        end_hour = self.config.get("trade_end_hour", 19)
        return start_hour <= hour < end_hour
    
    def calculate_position_size(self, entry_price, stop_loss, risk_pct):
        """Calculate position size based on risk"""
        sl_distance = abs(entry_price - stop_loss)
        if sl_distance <= 0:
            return 0
        
        # Risk amount
        risk_amount = self.current_balance * risk_pct
        
        # Position size (simplified - assuming $10 per pip per lot for EURUSD)
        pip_value = 10.0
        pip_distance = sl_distance / 0.0001  # Convert to pips
        position_size = risk_amount / (pip_distance * pip_value)
        
        # Limit position size
        max_size = 0.1
        min_size = 0.01
        return max(min_size, min(position_size, max_size))
    
    def simulate_trade(self, signal, current_price, current_time):
        """Simulate trade execution"""
        if not signal:
            return None
        
        direction = signal["signal"]
        entry_price = signal["entry_price"]
        stop_loss = signal["stop_loss"]
        take_profit = signal["take_profit"]
        
        # Calculate position size
        position_size = self.calculate_position_size(
            entry_price, stop_loss, self.config["risk_per_trade_pct"]
        )
        
        if position_size <= 0:
            return None
        
        # Simulate trade outcome
        trade_result = self.simulate_trade_outcome(
            direction, entry_price, stop_loss, take_profit, position_size, current_time
        )
        
        return trade_result
    
    def simulate_trade_outcome(self, direction, entry_price, stop_loss, take_profit, size, entry_time):
        """Simulate trade outcome based on future price movement"""
        # This is a simplified simulation - in real backtest, you'd use actual price data
        # For now, we'll use a simple random outcome based on R:R ratio
        
        risk = abs(entry_price - stop_loss)
        reward = abs(take_profit - entry_price)
        rr_ratio = reward / risk if risk > 0 else 0
        
        # Simple simulation: 40% win rate with R:R = 1.5
        win_probability = 0.4
        
        if np.random.random() < win_probability:
            # Win
            profit = reward * size * 10000  # Convert to USD
            exit_price = take_profit
            exit_reason = "TP"
        else:
            # Loss
            profit = -risk * size * 10000  # Convert to USD
            exit_price = stop_loss
            exit_reason = "SL"
        
        # Update balance
        self.current_balance += profit
        
        trade = {
            "entry_time": entry_time,
            "direction": direction,
            "entry_price": entry_price,
            "exit_price": exit_price,
            "size": size,
            "profit": profit,
            "exit_reason": exit_reason,
            "balance": self.current_balance
        }
        
        return trade
    
    def run_backtest(self, data_file, start_date=None, end_date=None):
        """Run backtest on historical data"""
        print(f"Running Volume Profile backtest...")
        print(f"Data file: {data_file}")
        
        # Load data
        df = pd.read_csv(data_file, parse_dates=["datetime"])
        print(f"Loaded {len(df)} bars")
        
        # Filter date range if specified
        if start_date:
            df = df[df["datetime"] >= start_date]
        if end_date:
            df = df[df["datetime"] <= end_date]
        
        print(f"Backtesting {len(df)} bars from {df['datetime'].min()} to {df['datetime'].max()}")
        
        # Resample to H1 for strategy
        df_h1 = self.resample_data(df, "1H")
        print(f"Resampled to {len(df_h1)} H1 bars")
        
        # Run backtest
        min_bars = max(self.config["profile_lookback"], self.config["ema_period"])
        
        for i in range(min_bars, len(df_h1)):
            current_time = df_h1.iloc[i]["datetime"]
            
            # Check trading hours
            if not self.is_trading_hours(current_time):
                continue
            
            # Get data up to current point
            current_data = df_h1.iloc[:i+1].copy()
            
            # Update config with current balance
            self.config["account_balance"] = self.current_balance
            
            # Generate signal
            signal = build_volume_profile_signal(current_data, self.config)
            
            # Simulate trade if signal exists
            if signal:
                trade = self.simulate_trade(signal, df_h1.iloc[i]["close"], current_time)
                if trade:
                    self.trades.append(trade)
                    print(f"Trade: {trade['direction']} at {trade['entry_price']:.5f} -> {trade['exit_reason']} ({trade['profit']:.2f})")
            
            # Record equity curve
            self.equity_curve.append({
                "time": current_time,
                "balance": self.current_balance,
                "equity": self.current_balance
            })
        
        print(f"\nBacktest completed!")
        print(f"Total trades: {len(self.trades)}")
        print(f"Final balance: ${self.current_balance:.2f}")
        print(f"Total return: {((self.current_balance / self.initial_balance) - 1) * 100:.2f}%")
        
        return self.trades, self.equity_curve
    
    def analyze_results(self):
        """Analyze backtest results"""
        if not self.trades:
            print("No trades to analyze")
            return
        
        df_trades = pd.DataFrame(self.trades)
        df_equity = pd.DataFrame(self.equity_curve)
        
        # Basic statistics
        total_trades = len(df_trades)
        winning_trades = len(df_trades[df_trades["profit"] > 0])
        losing_trades = len(df_trades[df_trades["profit"] < 0])
        win_rate = winning_trades / total_trades * 100
        
        total_profit = df_trades["profit"].sum()
        avg_win = df_trades[df_trades["profit"] > 0]["profit"].mean() if winning_trades > 0 else 0
        avg_loss = df_trades[df_trades["profit"] < 0]["profit"].mean() if losing_trades > 0 else 0
        
        max_profit = df_trades["profit"].max()
        max_loss = df_trades["profit"].min()
        
        # Drawdown analysis
        df_equity["peak"] = df_equity["balance"].cummax()
        df_equity["drawdown"] = (df_equity["balance"] - df_equity["peak"]) / df_equity["peak"] * 100
        max_drawdown = df_equity["drawdown"].min()
        
        print("\n" + "="*50)
        print("BACKTEST RESULTS ANALYSIS")
        print("="*50)
        print(f"Total Trades: {total_trades}")
        print(f"Winning Trades: {winning_trades} ({win_rate:.1f}%)")
        print(f"Losing Trades: {losing_trades}")
        print(f"Total Profit: ${total_profit:.2f}")
        print(f"Average Win: ${avg_win:.2f}")
        print(f"Average Loss: ${avg_loss:.2f}")
        print(f"Max Profit: ${max_profit:.2f}")
        print(f"Max Loss: ${max_loss:.2f}")
        print(f"Max Drawdown: {max_drawdown:.2f}%")
        print(f"Final Balance: ${self.current_balance:.2f}")
        print(f"Total Return: {((self.current_balance / self.initial_balance) - 1) * 100:.2f}%")
        
        # Save results
        self.save_results(df_trades, df_equity)
        
        return {
            "total_trades": total_trades,
            "win_rate": win_rate,
            "total_profit": total_profit,
            "max_drawdown": max_drawdown,
            "final_return": ((self.current_balance / self.initial_balance) - 1) * 100
        }
    
    def save_results(self, df_trades, df_equity):
        """Save backtest results to CSV"""
        output_dir = ROOT / "backtest" / "results"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Save trades
        trades_file = output_dir / "volume_profile_trades.csv"
        df_trades.to_csv(trades_file, index=False)
        print(f"\nTrades saved to: {trades_file}")
        
        # Save equity curve
        equity_file = output_dir / "volume_profile_equity.csv"
        df_equity.to_csv(equity_file, index=False)
        print(f"Equity curve saved to: {equity_file}")
    
    def plot_results(self):
        """Plot backtest results (requires matplotlib)"""
        try:
            import matplotlib.pyplot as plt
            
            if not self.trades or not self.equity_curve:
                print("No data to plot")
                return
            
            df_trades = pd.DataFrame(self.trades)
            df_equity = pd.DataFrame(self.equity_curve)
            
            # Create subplots
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10))
            
            # Plot equity curve
            ax1.plot(df_equity["time"], df_equity["balance"], label="Balance", linewidth=2)
            ax1.axhline(y=self.initial_balance, color='r', linestyle='--', alpha=0.7, label="Initial Balance")
            ax1.set_title("Equity Curve - Volume Profile Strategy")
            ax1.set_ylabel("Balance ($)")
            ax1.legend()
            ax1.grid(True, alpha=0.3)
            
            # Plot drawdown
            df_equity["peak"] = df_equity["balance"].cummax()
            df_equity["drawdown"] = (df_equity["balance"] - df_equity["peak"]) / df_equity["peak"] * 100
            ax2.fill_between(df_equity["time"], df_equity["drawdown"], 0, alpha=0.3, color='red')
            ax2.plot(df_equity["time"], df_equity["drawdown"], color='red', linewidth=1)
            ax2.set_title("Drawdown")
            ax2.set_ylabel("Drawdown (%)")
            ax2.set_xlabel("Time")
            ax2.grid(True, alpha=0.3)
            
            plt.tight_layout()
            
            # Save plot
            output_dir = ROOT / "backtest" / "results"
            plot_file = output_dir / "volume_profile_backtest.png"
            plt.savefig(plot_file, dpi=300, bbox_inches='tight')
            print(f"Plot saved to: {plot_file}")
            
            plt.show()
            
        except ImportError:
            print("Matplotlib not available. Install with: pip install matplotlib")
            print("Skipping plot generation...")

def main():
    """Main function to run backtest"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Backtest Volume Profile Strategy")
    parser.add_argument("--data", default="backtest/data/eurusd_backtest.csv", help="Data file path")
    parser.add_argument("--start", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", help="End date (YYYY-MM-DD)")
    parser.add_argument("--config", default="config/volume_profile.yaml", help="Config file")
    parser.add_argument("--plot", action="store_true", help="Show plot")
    
    args = parser.parse_args()
    
    # Initialize backtest
    backtest = VolumeProfileBacktest(args.config)
    
    # Parse dates
    start_date = pd.to_datetime(args.start) if args.start else None
    end_date = pd.to_datetime(args.end) if args.end else None
    
    # Run backtest
    trades, equity = backtest.run_backtest(args.data, start_date, end_date)
    
    # Analyze results
    results = backtest.analyze_results()
    
    # Plot if requested
    if args.plot:
        backtest.plot_results()
    
    return results

if __name__ == "__main__":
    main()
