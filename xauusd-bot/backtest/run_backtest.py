"""
Backtest Runner
Main script to run backtests for all strategies
"""

import sys
import os
import yaml
from datetime import datetime, timedelta
from typing import Dict, List
import logging

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtest.backtest_engine import BacktestEngine, BacktestResult
from backtest.data_manager import DataManager
from backtest.performance_analyzer import PerformanceAnalyzer
from strategies.registry import build as build_strategy

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BacktestRunner:
    """Main backtest runner"""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = config_dir
        self.data_manager = DataManager()
        self.performance_analyzer = PerformanceAnalyzer()
        
    def run_strategy_backtest(self, strategy_name: str, start_date: datetime, 
                            end_date: datetime, config: Dict = None) -> BacktestResult:
        """Run backtest for a specific strategy"""
        try:
            logger.info(f"Running backtest for {strategy_name}")
            
            # Load strategy configuration
            if config is None:
                config = self._load_strategy_config(strategy_name)
            
            # Load historical data
            logger.info("Loading historical data...")
            data = self.data_manager.load_historical_data(
                start_date, end_date, timeframe="M5"
            )
            
            if data.empty:
                logger.error("No historical data loaded")
                return None
            
            # Prepare data for backtesting
            data = self.data_manager.prepare_backtest_data(data)
            
            # Validate data quality
            quality_check = self.data_manager.validate_data_quality(data)
            if not quality_check['is_valid']:
                logger.warning(f"Data quality issues: {quality_check['issues']}")
            
            # Create strategy instance
            strategy_class = self._get_strategy_class(strategy_name)
            if not strategy_class:
                logger.error(f"Strategy {strategy_name} not found")
                return None
            
            # Create backtest engine
            engine = BacktestEngine(
                initial_capital=10000,
                commission=0.0,  # No commission for now
                spread=0.5  # 0.5 point spread
            )
            
            # Run backtest
            logger.info("Running backtest...")
            result = engine.run_backtest(data, strategy_class, config)
            
            # Analyze results
            logger.info("Analyzing results...")
            analysis = self.performance_analyzer.analyze_performance(result, strategy_name)
            
            # Generate report
            report = self.performance_analyzer.generate_report(analysis, strategy_name)
            print(f"\n{report}")
            
            # Save results
            self._save_backtest_results(result, strategy_name, start_date, end_date)
            
            return result
            
        except Exception as e:
            logger.error(f"Error running backtest for {strategy_name}: {e}")
            return None
    
    def run_all_strategies_backtest(self, start_date: datetime, end_date: datetime):
        """Run backtest for all available strategies"""
        try:
            strategies = ['london_orb', 'inside_day', 'sr_profile']
            results = {}
            
            for strategy_name in strategies:
                logger.info(f"\n{'='*50}")
                logger.info(f"Testing strategy: {strategy_name}")
                logger.info(f"{'='*50}")
                
                result = self.run_strategy_backtest(strategy_name, start_date, end_date)
                if result:
                    results[strategy_name] = result
                else:
                    logger.error(f"Failed to run backtest for {strategy_name}")
            
            # Compare results
            self._compare_strategy_results(results)
            
            return results
            
        except Exception as e:
            logger.error(f"Error running all strategies backtest: {e}")
            return {}
    
    def _load_strategy_config(self, strategy_name: str) -> Dict:
        """Load strategy configuration"""
        try:
            config_file = f"{self.config_dir}/{strategy_name}.yaml"
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    return yaml.safe_load(f)
            else:
                logger.warning(f"Config file not found: {config_file}")
                return {}
        except Exception as e:
            logger.error(f"Error loading config for {strategy_name}: {e}")
            return {}
    
    def _get_strategy_class(self, strategy_name: str):
        """Get strategy class"""
        try:
            # Import strategy modules
            if strategy_name == 'london_orb':
                from strategies.london_orb import LondonORB
                return LondonORB
            elif strategy_name == 'inside_day':
                from strategies.inside_day import InsideDay
                return InsideDay
            elif strategy_name == 'sr_profile':
                from strategies.sr_profile import SRProfile
                return SRProfile
            else:
                logger.error(f"Unknown strategy: {strategy_name}")
                return None
        except Exception as e:
            logger.error(f"Error getting strategy class for {strategy_name}: {e}")
            return None
    
    def _save_backtest_results(self, result: BacktestResult, strategy_name: str, 
                             start_date: datetime, end_date: datetime):
        """Save backtest results"""
        try:
            results_dir = "backtest/results"
            os.makedirs(results_dir, exist_ok=True)
            
            # Save trades to CSV
            if result.trades:
                import pandas as pd
                trades_df = pd.DataFrame(result.trades)
                trades_file = f"{results_dir}/{strategy_name}_trades_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.csv"
                trades_df.to_csv(trades_file, index=False)
                logger.info(f"Trades saved to {trades_file}")
            
            # Save equity curve
            if result.equity_curve:
                equity_df = pd.DataFrame(result.equity_curve)
                equity_file = f"{results_dir}/{strategy_name}_equity_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.csv"
                equity_df.to_csv(equity_file, index=False)
                logger.info(f"Equity curve saved to {equity_file}")
            
        except Exception as e:
            logger.error(f"Error saving backtest results: {e}")
    
    def _compare_strategy_results(self, results: Dict):
        """Compare results across strategies"""
        try:
            if not results:
                logger.info("No results to compare")
                return
            
            logger.info(f"\n{'='*60}")
            logger.info("STRATEGY COMPARISON")
            logger.info(f"{'='*60}")
            
            comparison_data = []
            for strategy_name, result in results.items():
                comparison_data.append({
                    'Strategy': strategy_name,
                    'Total Trades': result.total_trades,
                    'Win Rate (%)': f"{result.win_rate:.1f}",
                    'Total P&L ($)': f"{result.total_pnl:.2f}",
                    'Profit Factor': f"{result.profit_factor:.2f}",
                    'Sharpe Ratio': f"{result.sharpe_ratio:.2f}",
                    'Max DD (%)': f"{result.max_drawdown:.1f}"
                })
            
            # Print comparison table
            if comparison_data:
                import pandas as pd
                comparison_df = pd.DataFrame(comparison_data)
                print(comparison_df.to_string(index=False))
            
            # Find best strategy
            best_strategy = max(results.items(), 
                              key=lambda x: x[1].total_pnl if x[1].total_pnl > 0 else -float('inf'))
            
            logger.info(f"\nBest performing strategy: {best_strategy[0]}")
            logger.info(f"Total P&L: ${best_strategy[1].total_pnl:.2f}")
            
        except Exception as e:
            logger.error(f"Error comparing strategy results: {e}")


def main():
    """Main function"""
    try:
        # Configuration
        start_date = datetime(2024, 1, 1)
        end_date = datetime(2024, 12, 31)
        
        # Create backtest runner
        runner = BacktestRunner()
        
        # Run backtest for all strategies
        results = runner.run_all_strategies_backtest(start_date, end_date)
        
        if results:
            logger.info(f"\nBacktest completed for {len(results)} strategies")
        else:
            logger.error("No backtest results generated")
            
    except Exception as e:
        logger.error(f"Error in main: {e}")


if __name__ == "__main__":
    main()
