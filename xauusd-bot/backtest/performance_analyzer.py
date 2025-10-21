"""
Performance Analyzer
Analyzes backtest results and generates reports
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import logging
import json
import os

# Optional imports for visualization
try:
    import matplotlib.pyplot as plt
    import seaborn as sns
    HAS_PLOTTING = True
except ImportError:
    HAS_PLOTTING = False

logger = logging.getLogger(__name__)


class PerformanceAnalyzer:
    """Analyzes backtest performance and generates reports"""
    
    def __init__(self, results_dir: str = "backtest/results"):
        self.results_dir = results_dir
        os.makedirs(results_dir, exist_ok=True)
        
    def analyze_performance(self, backtest_result, strategy_name: str = "Unknown") -> Dict:
        """Comprehensive performance analysis"""
        try:
            logger.info(f"Analyzing performance for {strategy_name}")
            
            analysis = {
                'strategy_name': strategy_name,
                'analysis_date': datetime.now().isoformat(),
                'basic_metrics': self._calculate_basic_metrics(backtest_result),
                'risk_metrics': self._calculate_risk_metrics(backtest_result),
                'trade_analysis': self._analyze_trades(backtest_result),
                'equity_analysis': self._analyze_equity_curve(backtest_result),
                'monthly_analysis': self._analyze_monthly_performance(backtest_result),
                'recommendations': self._generate_recommendations(backtest_result)
            }
            
            # Save analysis
            self._save_analysis(analysis, strategy_name)
            
            logger.info(f"Performance analysis completed for {strategy_name}")
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing performance: {e}")
            return {}
    
    def _calculate_basic_metrics(self, result) -> Dict:
        """Calculate basic performance metrics"""
        try:
            return {
                'total_trades': result.total_trades,
                'winning_trades': result.winning_trades,
                'losing_trades': result.losing_trades,
                'win_rate': result.win_rate,
                'total_pnl': result.total_pnl,
                'avg_pnl_per_trade': result.total_pnl / result.total_trades if result.total_trades > 0 else 0,
                'profit_factor': result.profit_factor,
                'sharpe_ratio': result.sharpe_ratio,
                'max_drawdown': result.max_drawdown,
                'avg_trade_duration': result.avg_trade_duration
            }
        except Exception as e:
            logger.error(f"Error calculating basic metrics: {e}")
            return {}
    
    def _calculate_risk_metrics(self, result) -> Dict:
        """Calculate risk-related metrics"""
        try:
            if not result.trades:
                return {}
            
            trades_df = pd.DataFrame(result.trades)
            
            # Calculate various risk metrics
            returns = trades_df['pnl'].values
            positive_returns = returns[returns > 0]
            negative_returns = returns[returns < 0]
            
            risk_metrics = {
                'max_consecutive_wins': self._max_consecutive_wins(trades_df),
                'max_consecutive_losses': self._max_consecutive_losses(trades_df),
                'avg_win': np.mean(positive_returns) if len(positive_returns) > 0 else 0,
                'avg_loss': np.mean(negative_returns) if len(negative_returns) > 0 else 0,
                'largest_win': np.max(positive_returns) if len(positive_returns) > 0 else 0,
                'largest_loss': np.min(negative_returns) if len(negative_returns) > 0 else 0,
                'volatility': np.std(returns),
                'var_95': np.percentile(returns, 5),  # 95% VaR
                'var_99': np.percentile(returns, 1),  # 99% VaR
                'recovery_factor': result.total_pnl / result.max_drawdown if result.max_drawdown > 0 else 0
            }
            
            return risk_metrics
            
        except Exception as e:
            logger.error(f"Error calculating risk metrics: {e}")
            return {}
    
    def _analyze_trades(self, result) -> Dict:
        """Analyze individual trades"""
        try:
            if not result.trades:
                return {}
            
            trades_df = pd.DataFrame(result.trades)
            
            # Trade duration analysis
            duration_stats = {
                'avg_duration_hours': trades_df['duration'].mean(),
                'min_duration_hours': trades_df['duration'].min(),
                'max_duration_hours': trades_df['duration'].max(),
                'median_duration_hours': trades_df['duration'].median()
            }
            
            # Trade size analysis
            size_stats = {
                'avg_size': trades_df['size'].mean(),
                'min_size': trades_df['size'].min(),
                'max_size': trades_df['size'].max(),
                'size_volatility': trades_df['size'].std()
            }
            
            # Exit reason analysis
            exit_reasons = trades_df['reason'].value_counts().to_dict()
            
            # Best and worst trades
            best_trade = trades_df.loc[trades_df['pnl'].idxmax()].to_dict()
            worst_trade = trades_df.loc[trades_df['pnl'].idxmin()].to_dict()
            
            return {
                'duration_stats': duration_stats,
                'size_stats': size_stats,
                'exit_reasons': exit_reasons,
                'best_trade': best_trade,
                'worst_trade': worst_trade
            }
            
        except Exception as e:
            logger.error(f"Error analyzing trades: {e}")
            return {}
    
    def _analyze_equity_curve(self, result) -> Dict:
        """Analyze equity curve"""
        try:
            if not result.equity_curve:
                return {}
            
            equity_df = pd.DataFrame(result.equity_curve)
            equity_df['time'] = pd.to_datetime(equity_df['time'])
            
            # Calculate equity curve metrics
            equity_values = equity_df['equity'].values
            returns = np.diff(equity_values) / equity_values[:-1]
            
            equity_analysis = {
                'final_equity': equity_values[-1],
                'max_equity': np.max(equity_values),
                'min_equity': np.min(equity_values),
                'equity_volatility': np.std(returns),
                'equity_sharpe': np.mean(returns) / np.std(returns) if np.std(returns) > 0 else 0,
                'max_drawdown_period': self._find_max_drawdown_period(equity_df),
                'recovery_periods': self._find_recovery_periods(equity_df)
            }
            
            return equity_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing equity curve: {e}")
            return {}
    
    def _analyze_monthly_performance(self, result) -> Dict:
        """Analyze monthly performance"""
        try:
            if not result.monthly_returns:
                return {}
            
            monthly_data = result.monthly_returns
            monthly_pnl = list(monthly_data.values())
            
            monthly_analysis = {
                'total_months': len(monthly_data),
                'profitable_months': len([p for p in monthly_pnl if p > 0]),
                'losing_months': len([p for p in monthly_pnl if p < 0]),
                'monthly_win_rate': len([p for p in monthly_pnl if p > 0]) / len(monthly_pnl) * 100,
                'avg_monthly_pnl': np.mean(monthly_pnl),
                'best_month': max(monthly_data.items(), key=lambda x: x[1]),
                'worst_month': min(monthly_data.items(), key=lambda x: x[1]),
                'monthly_volatility': np.std(monthly_pnl),
                'monthly_returns': monthly_data
            }
            
            return monthly_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing monthly performance: {e}")
            return {}
    
    def _max_consecutive_wins(self, trades_df: pd.DataFrame) -> int:
        """Calculate maximum consecutive wins"""
        try:
            wins = (trades_df['pnl'] > 0).astype(int)
            max_consecutive = 0
            current_consecutive = 0
            
            for win in wins:
                if win:
                    current_consecutive += 1
                    max_consecutive = max(max_consecutive, current_consecutive)
                else:
                    current_consecutive = 0
            
            return max_consecutive
        except Exception:
            return 0
    
    def _max_consecutive_losses(self, trades_df: pd.DataFrame) -> int:
        """Calculate maximum consecutive losses"""
        try:
            losses = (trades_df['pnl'] < 0).astype(int)
            max_consecutive = 0
            current_consecutive = 0
            
            for loss in losses:
                if loss:
                    current_consecutive += 1
                    max_consecutive = max(max_consecutive, current_consecutive)
                else:
                    current_consecutive = 0
            
            return max_consecutive
        except Exception:
            return 0
    
    def _find_max_drawdown_period(self, equity_df: pd.DataFrame) -> Dict:
        """Find the period of maximum drawdown"""
        try:
            equity_values = equity_df['equity'].values
            peak = equity_values[0]
            max_dd = 0
            dd_start = 0
            dd_end = 0
            
            for i, value in enumerate(equity_values):
                if value > peak:
                    peak = value
                else:
                    dd = (peak - value) / peak
                    if dd > max_dd:
                        max_dd = dd
                        dd_start = equity_df.iloc[0]['time']  # Simplified
                        dd_end = equity_df.iloc[i]['time']
            
            return {
                'max_drawdown': max_dd * 100,
                'start_date': dd_start,
                'end_date': dd_end
            }
        except Exception:
            return {}
    
    def _find_recovery_periods(self, equity_df: pd.DataFrame) -> List[Dict]:
        """Find recovery periods from drawdowns"""
        try:
            # Simplified implementation
            return []
        except Exception:
            return []
    
    def _generate_recommendations(self, result) -> List[str]:
        """Generate recommendations based on results"""
        try:
            recommendations = []
            
            # Win rate recommendations
            if result.win_rate < 40:
                recommendations.append("Low win rate - consider improving entry signals")
            elif result.win_rate > 70:
                recommendations.append("High win rate - consider increasing position sizes")
            
            # Drawdown recommendations
            if result.max_drawdown > 20:
                recommendations.append("High drawdown - consider reducing position sizes or improving risk management")
            
            # Profit factor recommendations
            if result.profit_factor < 1.0:
                recommendations.append("Negative profit factor - strategy needs improvement")
            elif result.profit_factor > 2.0:
                recommendations.append("Good profit factor - consider scaling up")
            
            # Trade frequency recommendations
            if result.total_trades < 10:
                recommendations.append("Low trade frequency - consider relaxing entry conditions")
            elif result.total_trades > 100:
                recommendations.append("High trade frequency - consider tightening entry conditions")
            
            return recommendations
        except Exception:
            return []
    
    def _save_analysis(self, analysis: Dict, strategy_name: str):
        """Save analysis to file"""
        try:
            filename = f"{strategy_name}_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            filepath = os.path.join(self.results_dir, filename)
            
            with open(filepath, 'w') as f:
                json.dump(analysis, f, indent=2, default=str)
            
            logger.info(f"Analysis saved to {filepath}")
            
        except Exception as e:
            logger.error(f"Error saving analysis: {e}")
    
    def generate_report(self, analysis: Dict, strategy_name: str) -> str:
        """Generate text report"""
        try:
            report = f"""
# Backtest Report: {strategy_name}
Generated: {analysis.get('analysis_date', 'Unknown')}

## Basic Metrics
- Total Trades: {analysis.get('basic_metrics', {}).get('total_trades', 0)}
- Win Rate: {analysis.get('basic_metrics', {}).get('win_rate', 0):.1f}%
- Total P&L: ${analysis.get('basic_metrics', {}).get('total_pnl', 0):.2f}
- Profit Factor: {analysis.get('basic_metrics', {}).get('profit_factor', 0):.2f}
- Sharpe Ratio: {analysis.get('basic_metrics', {}).get('sharpe_ratio', 0):.2f}
- Max Drawdown: {analysis.get('basic_metrics', {}).get('max_drawdown', 0):.1f}%

## Risk Metrics
- Max Consecutive Wins: {analysis.get('risk_metrics', {}).get('max_consecutive_wins', 0)}
- Max Consecutive Losses: {analysis.get('risk_metrics', {}).get('max_consecutive_losses', 0)}
- Average Win: ${analysis.get('risk_metrics', {}).get('avg_win', 0):.2f}
- Average Loss: ${analysis.get('risk_metrics', {}).get('avg_loss', 0):.2f}
- Recovery Factor: {analysis.get('risk_metrics', {}).get('recovery_factor', 0):.2f}

## Monthly Performance
- Profitable Months: {analysis.get('monthly_analysis', {}).get('profitable_months', 0)}
- Monthly Win Rate: {analysis.get('monthly_analysis', {}).get('monthly_win_rate', 0):.1f}%
- Average Monthly P&L: ${analysis.get('monthly_analysis', {}).get('avg_monthly_pnl', 0):.2f}

## Recommendations
"""
            
            recommendations = analysis.get('recommendations', [])
            if recommendations:
                for i, rec in enumerate(recommendations, 1):
                    report += f"{i}. {rec}\n"
            else:
                report += "No specific recommendations.\n"
            
            return report
            
        except Exception as e:
            logger.error(f"Error generating report: {e}")
            return f"Error generating report: {str(e)}"
