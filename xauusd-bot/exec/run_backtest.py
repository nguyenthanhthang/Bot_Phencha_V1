"""
Backtest Execution Script
Simple script to run backtests from command line
"""

import sys
import os
from datetime import datetime, timedelta
import argparse

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtest.run_backtest import BacktestRunner


def main():
    """Main function with command line arguments"""
    parser = argparse.ArgumentParser(description='Run XAUUSD Trading Bot Backtests')
    
    parser.add_argument('--strategy', type=str, default='all',
                       help='Strategy to test (london_orb, inside_day, sr_profile, all)')
    parser.add_argument('--start-date', type=str, default='2024-01-01',
                       help='Start date (YYYY-MM-DD)')
    parser.add_argument('--end-date', type=str, default='2024-12-31',
                       help='End date (YYYY-MM-DD)')
    parser.add_argument('--config', type=str, default='config',
                       help='Configuration directory')
    
    args = parser.parse_args()
    
    try:
        # Parse dates
        start_date = datetime.strptime(args.start_date, '%Y-%m-%d')
        end_date = datetime.strptime(args.end_date, '%Y-%m-%d')
        
        print(f"Running backtest from {start_date} to {end_date}")
        print(f"Strategy: {args.strategy}")
        print("-" * 60)
        
        # Create backtest runner
        runner = BacktestRunner(args.config)
        
        if args.strategy == 'all':
            # Run all strategies
            results = runner.run_all_strategies_backtest(start_date, end_date)
            if results:
                print(f"\nBacktest completed for {len(results)} strategies")
            else:
                print("No backtest results generated")
        else:
            # Run specific strategy
            result = runner.run_strategy_backtest(args.strategy, start_date, end_date)
            if result:
                print(f"\nBacktest completed for {args.strategy}")
                print(f"Total trades: {result.total_trades}")
                print(f"Win rate: {result.win_rate:.1f}%")
                print(f"Total P&L: ${result.total_pnl:.2f}")
            else:
                print(f"Failed to run backtest for {args.strategy}")
                
    except Exception as e:
        print(f"Error: {e}")
        return


if __name__ == "__main__":
    main()
