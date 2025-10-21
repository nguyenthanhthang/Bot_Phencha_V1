"""
Backtest Engine
Core backtesting functionality for strategy testing
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import logging
from dataclasses import dataclass
import json

logger = logging.getLogger(__name__)


@dataclass
class BacktestResult:
    """Backtest result data structure"""
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    total_pnl: float
    max_drawdown: float
    sharpe_ratio: float
    profit_factor: float
    avg_trade_duration: float
    trades: List[Dict]
    equity_curve: List[Dict]
    monthly_returns: Dict


class BacktestEngine:
    """Main backtesting engine"""
    
    def __init__(self, initial_capital: float = 10000, commission: float = 0.0, spread: float = 0.0):
        self.initial_capital = initial_capital
        self.commission = commission
        self.spread = spread
        self.current_capital = initial_capital
        self.positions = []
        self.trades = []
        self.equity_curve = []
        self.max_equity = initial_capital
        self.max_drawdown = 0.0
        
    def run_backtest(self, data: pd.DataFrame, strategy, config: Dict) -> BacktestResult:
        """Run backtest on historical data"""
        try:
            logger.info(f"Starting backtest with {len(data)} bars")
            
            # Initialize strategy
            strategy_instance = strategy(config, {})
            
            # Process each bar
            for i in range(len(data)):
                current_bar = data.iloc[i]
                current_time = current_bar.name
                
                # Update equity curve
                self._update_equity_curve(current_time)
                
                # Check for strategy signals
                signal = self._get_strategy_signal(strategy_instance, data.iloc[:i+1], current_time)
                
                if signal:
                    self._process_signal(signal, current_bar, current_time)
                
                # Update existing positions
                self._update_positions(current_bar, current_time)
            
            # Close any remaining positions
            self._close_all_positions(data.iloc[-1], data.index[-1])
            
            # Calculate final results
            result = self._calculate_results()
            
            logger.info(f"Backtest completed: {result.total_trades} trades, {result.win_rate:.1f}% win rate")
            return result
            
        except Exception as e:
            logger.error(f"Error in backtest: {e}")
            return self._get_empty_result()
    
    def _get_strategy_signal(self, strategy, data: pd.DataFrame, current_time) -> Optional[Dict]:
        """Get signal from strategy"""
        try:
            # Try to get plan from strategy
            if hasattr(strategy, 'plan'):
                plan = strategy.plan(current_time)
                if plan:
                    return {
                        'type': 'plan',
                        'side': plan.side,
                        'entry_price': plan.legs[0].price if plan.legs else 0,
                        'stop_loss': plan.shared_sl,
                        'take_profit': plan.tp.get('tp1', 0),
                        'risk_pct': plan.legs[0].risk_pct if plan.legs else 0.5
                    }
            
            # Try to get signal from generate_signals method
            if hasattr(strategy, 'generate_signals'):
                # Prepare data in expected format
                data_dict = {
                    'D1': data.resample('D').agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'tick_volume': 'sum'}),
                    'H4': data.resample('4H').agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'tick_volume': 'sum'}),
                    'H1': data.resample('H').agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'tick_volume': 'sum'}),
                    'M15': data.resample('15T').agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'tick_volume': 'sum'}),
                    'M5': data
                }
                
                signal = strategy.generate_signals(data_dict)
                if signal:
                    return {
                        'type': 'signal',
                        'side': signal['action'].lower(),
                        'entry_price': signal['price'],
                        'signal_type': signal.get('type', 'unknown')
                    }
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting strategy signal: {e}")
            return None
    
    def _process_signal(self, signal: Dict, current_bar: pd.Series, current_time):
        """Process trading signal"""
        try:
            if signal['type'] == 'plan':
                self._execute_plan_signal(signal, current_bar, current_time)
            elif signal['type'] == 'signal':
                self._execute_simple_signal(signal, current_bar, current_time)
                
        except Exception as e:
            logger.error(f"Error processing signal: {e}")
    
    def _execute_plan_signal(self, signal: Dict, current_bar: pd.Series, current_time):
        """Execute plan-based signal"""
        try:
            entry_price = signal['entry_price']
            stop_loss = signal['stop_loss']
            take_profit = signal['take_profit']
            risk_pct = signal['risk_pct']
            
            # Calculate position size
            risk_amount = self.current_capital * (risk_pct / 100)
            stop_distance = abs(entry_price - stop_loss)
            
            if stop_distance > 0:
                position_size = risk_amount / stop_distance
            else:
                position_size = 0.01
            
            # Create position
            position = {
                'entry_time': current_time,
                'entry_price': entry_price,
                'stop_loss': stop_loss,
                'take_profit': take_profit,
                'size': position_size,
                'side': signal['side'],
                'status': 'open'
            }
            
            self.positions.append(position)
            logger.debug(f"Opened position: {signal['side']} {position_size:.2f} at {entry_price}")
            
        except Exception as e:
            logger.error(f"Error executing plan signal: {e}")
    
    def _execute_simple_signal(self, signal: Dict, current_bar: pd.Series, current_time):
        """Execute simple signal"""
        try:
            entry_price = signal['entry_price']
            side = signal['side']
            
            # Simple position sizing (1% risk)
            risk_amount = self.current_capital * 0.01
            position_size = risk_amount / (entry_price * 0.01)  # 1% stop loss assumption
            
            position = {
                'entry_time': current_time,
                'entry_price': entry_price,
                'stop_loss': entry_price * (0.99 if side == 'buy' else 1.01),
                'take_profit': entry_price * (1.02 if side == 'buy' else 0.98),
                'size': position_size,
                'side': side,
                'status': 'open'
            }
            
            self.positions.append(position)
            logger.debug(f"Opened position: {side} {position_size:.2f} at {entry_price}")
            
        except Exception as e:
            logger.error(f"Error executing simple signal: {e}")
    
    def _update_positions(self, current_bar: pd.Series, current_time):
        """Update existing positions"""
        try:
            current_price = current_bar['close']
            
            for position in self.positions[:]:  # Copy to avoid modification during iteration
                if position['status'] != 'open':
                    continue
                
                # Check stop loss
                if self._check_stop_loss(position, current_price):
                    self._close_position(position, current_price, current_time, 'stop_loss')
                    continue
                
                # Check take profit
                if self._check_take_profit(position, current_price):
                    self._close_position(position, current_price, current_time, 'take_profit')
                    continue
                
                # Check if position should be closed by time (e.g., end of day)
                if self._should_close_by_time(position, current_time):
                    self._close_position(position, current_price, current_time, 'time_exit')
                    
        except Exception as e:
            logger.error(f"Error updating positions: {e}")
    
    def _check_stop_loss(self, position: Dict, current_price: float) -> bool:
        """Check if stop loss is hit"""
        try:
            if position['side'] == 'buy':
                return current_price <= position['stop_loss']
            else:
                return current_price >= position['stop_loss']
        except Exception:
            return False
    
    def _check_take_profit(self, position: Dict, current_price: float) -> bool:
        """Check if take profit is hit"""
        try:
            if position['side'] == 'buy':
                return current_price >= position['take_profit']
            else:
                return current_price <= position['take_profit']
        except Exception:
            return False
    
    def _should_close_by_time(self, position: Dict, current_time) -> bool:
        """Check if position should be closed by time"""
        try:
            # Close positions at end of day (simplified)
            if hasattr(current_time, 'hour'):
                return current_time.hour >= 23  # Close at 23:00
            return False
        except Exception:
            return False
    
    def _close_position(self, position: Dict, exit_price: float, exit_time, reason: str):
        """Close position and record trade"""
        try:
            # Calculate P&L
            if position['side'] == 'buy':
                pnl = (exit_price - position['entry_price']) * position['size']
            else:
                pnl = (position['entry_price'] - exit_price) * position['size']
            
            # Apply commission and spread
            pnl -= self.commission
            if position['side'] == 'buy':
                pnl -= self.spread / 2
            else:
                pnl -= self.spread / 2
            
            # Update capital
            self.current_capital += pnl
            
            # Record trade
            trade = {
                'entry_time': position['entry_time'],
                'exit_time': exit_time,
                'entry_price': position['entry_price'],
                'exit_price': exit_price,
                'size': position['size'],
                'side': position['side'],
                'pnl': pnl,
                'reason': reason,
                'duration': (exit_time - position['entry_time']).total_seconds() / 3600  # hours
            }
            
            self.trades.append(trade)
            position['status'] = 'closed'
            
            logger.debug(f"Closed position: {position['side']} P&L: {pnl:.2f}")
            
        except Exception as e:
            logger.error(f"Error closing position: {e}")
    
    def _close_all_positions(self, final_bar: pd.Series, final_time):
        """Close all remaining positions at end of backtest"""
        try:
            final_price = final_bar['close']
            
            for position in self.positions:
                if position['status'] == 'open':
                    self._close_position(position, final_price, final_time, 'end_of_backtest')
                    
        except Exception as e:
            logger.error(f"Error closing all positions: {e}")
    
    def _update_equity_curve(self, current_time):
        """Update equity curve"""
        try:
            # Calculate current equity (capital + unrealized P&L)
            unrealized_pnl = 0
            for position in self.positions:
                if position['status'] == 'open':
                    # Simplified unrealized P&L calculation
                    # In real implementation, you'd use current market price
                    unrealized_pnl += 0  # Placeholder
            
            current_equity = self.current_capital + unrealized_pnl
            
            # Update max equity and drawdown
            if current_equity > self.max_equity:
                self.max_equity = current_equity
            
            drawdown = (self.max_equity - current_equity) / self.max_equity
            if drawdown > self.max_drawdown:
                self.max_drawdown = drawdown
            
            # Record equity point
            self.equity_curve.append({
                'time': current_time,
                'equity': current_equity,
                'drawdown': drawdown
            })
            
        except Exception as e:
            logger.error(f"Error updating equity curve: {e}")
    
    def _calculate_results(self) -> BacktestResult:
        """Calculate backtest results"""
        try:
            if not self.trades:
                return self._get_empty_result()
            
            # Basic statistics
            total_trades = len(self.trades)
            winning_trades = len([t for t in self.trades if t['pnl'] > 0])
            losing_trades = total_trades - winning_trades
            win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
            
            # P&L statistics
            total_pnl = sum(t['pnl'] for t in self.trades)
            avg_trade_duration = np.mean([t['duration'] for t in self.trades]) if self.trades else 0
            
            # Profit factor
            gross_profit = sum(t['pnl'] for t in self.trades if t['pnl'] > 0)
            gross_loss = abs(sum(t['pnl'] for t in self.trades if t['pnl'] < 0))
            profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
            
            # Sharpe ratio (simplified)
            returns = [t['pnl'] / self.initial_capital for t in self.trades]
            sharpe_ratio = np.mean(returns) / np.std(returns) if np.std(returns) > 0 else 0
            
            # Monthly returns
            monthly_returns = self._calculate_monthly_returns()
            
            return BacktestResult(
                total_trades=total_trades,
                winning_trades=winning_trades,
                losing_trades=losing_trades,
                win_rate=win_rate,
                total_pnl=total_pnl,
                max_drawdown=self.max_drawdown * 100,
                sharpe_ratio=sharpe_ratio,
                profit_factor=profit_factor,
                avg_trade_duration=avg_trade_duration,
                trades=self.trades,
                equity_curve=self.equity_curve,
                monthly_returns=monthly_returns
            )
            
        except Exception as e:
            logger.error(f"Error calculating results: {e}")
            return self._get_empty_result()
    
    def _calculate_monthly_returns(self) -> Dict:
        """Calculate monthly returns"""
        try:
            monthly_pnl = {}
            
            for trade in self.trades:
                month_key = trade['entry_time'].strftime('%Y-%m')
                if month_key not in monthly_pnl:
                    monthly_pnl[month_key] = 0
                monthly_pnl[month_key] += trade['pnl']
            
            return monthly_pnl
            
        except Exception as e:
            logger.error(f"Error calculating monthly returns: {e}")
            return {}
    
    def _get_empty_result(self) -> BacktestResult:
        """Get empty result structure"""
        return BacktestResult(
            total_trades=0,
            winning_trades=0,
            losing_trades=0,
            win_rate=0,
            total_pnl=0,
            max_drawdown=0,
            sharpe_ratio=0,
            profit_factor=0,
            avg_trade_duration=0,
            trades=[],
            equity_curve=[],
            monthly_returns={}
        )
