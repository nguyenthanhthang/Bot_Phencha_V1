"""
Risk Management
Position sizing based on %risk_per_idea and ATR-adaptive calculations
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class RiskManager:
    """Risk management for position sizing and risk control"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.risk_config = config.get('risk', {})
        self.max_concurrent_trades = self.risk_config.get('max_concurrent_trades', 3)
        self.max_daily_risk = self.risk_config.get('max_daily_risk', 2.0)
        self.risk_per_idea = self.risk_config.get('risk_per_idea', 0.5)
        self.min_risk_reward = self.risk_config.get('min_risk_reward', 1.5)
        self.atr_multiplier = self.risk_config.get('atr_multiplier', 2.0)
        
        # Track daily risk
        self.daily_risk_used = 0.0
        self.daily_reset_time = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        self.active_trades = {}
        
    def calculate_position_size(self, account_balance: float, entry_price: float, 
                              stop_loss: float, signal_confidence: float = 1.0) -> Dict:
        """Calculate position size based on risk management rules"""
        try:
            # Reset daily risk if new day
            self._reset_daily_risk_if_needed()
            
            # Calculate risk amount
            risk_amount = self._calculate_risk_amount(account_balance, signal_confidence)
            
            # Calculate stop loss distance
            stop_distance = abs(entry_price - stop_loss)
            if stop_distance <= 0:
                logger.error("Invalid stop loss distance")
                return {'size': 0, 'risk_amount': 0, 'error': 'Invalid stop loss'}
            
            # Calculate position size
            position_size = risk_amount / stop_distance
            
            # Apply position size limits
            position_size = self._apply_position_limits(position_size, account_balance)
            
            # Calculate actual risk
            actual_risk = position_size * stop_distance
            actual_risk_percent = (actual_risk / account_balance) * 100
            
            return {
                'size': round(position_size, 2),
                'risk_amount': round(actual_risk, 2),
                'risk_percent': round(actual_risk_percent, 2),
                'stop_distance': stop_distance,
                'signal_confidence': signal_confidence
            }
            
        except Exception as e:
            logger.error(f"Error calculating position size: {e}")
            return {'size': 0, 'risk_amount': 0, 'error': str(e)}
    
    def calculate_atr_adaptive_stop(self, df: pd.DataFrame, atr_period: int = 14, 
                                  atr_multiplier: float = None) -> float:
        """Calculate ATR-adaptive stop loss"""
        try:
            if atr_multiplier is None:
                atr_multiplier = self.atr_multiplier
            
            if len(df) < atr_period:
                logger.warning("Insufficient data for ATR calculation")
                return 0.001  # Default stop distance
            
            # Calculate ATR
            atr = self._calculate_atr(df, atr_period)
            if atr is None or atr <= 0:
                return 0.001
            
            # Return ATR-based stop distance
            return atr * atr_multiplier
            
        except Exception as e:
            logger.error(f"Error calculating ATR adaptive stop: {e}")
            return 0.001
    
    def validate_trade_risk(self, trade_info: Dict, account_balance: float) -> Dict:
        """Validate if trade meets risk requirements"""
        try:
            validation_result = {
                'is_valid': True,
                'warnings': [],
                'errors': [],
                'risk_metrics': {}
            }
            
            # Check concurrent trades limit
            if len(self.active_trades) >= self.max_concurrent_trades:
                validation_result['is_valid'] = False
                validation_result['errors'].append(f"Maximum concurrent trades limit reached: {self.max_concurrent_trades}")
            
            # Check daily risk limit
            trade_risk_percent = trade_info.get('risk_percent', 0)
            if self.daily_risk_used + trade_risk_percent > self.max_daily_risk:
                validation_result['is_valid'] = False
                validation_result['errors'].append(f"Daily risk limit would be exceeded: {self.daily_risk_used + trade_risk_percent:.2f}% > {self.max_daily_risk}%")
            
            # Check minimum risk-reward ratio
            risk_reward_ratio = self._calculate_risk_reward_ratio(trade_info)
            if risk_reward_ratio < self.min_risk_reward:
                validation_result['warnings'].append(f"Risk-reward ratio below minimum: {risk_reward_ratio:.2f} < {self.min_risk_reward}")
            
            # Check position size limits
            position_size = trade_info.get('size', 0)
            if position_size <= 0:
                validation_result['is_valid'] = False
                validation_result['errors'].append("Invalid position size")
            
            # Calculate risk metrics
            validation_result['risk_metrics'] = {
                'concurrent_trades': len(self.active_trades),
                'daily_risk_used': self.daily_risk_used,
                'trade_risk_percent': trade_risk_percent,
                'total_risk_after_trade': self.daily_risk_used + trade_risk_percent,
                'risk_reward_ratio': risk_reward_ratio
            }
            
            return validation_result
            
        except Exception as e:
            logger.error(f"Error validating trade risk: {e}")
            return {
                'is_valid': False,
                'warnings': [],
                'errors': [f"Validation error: {str(e)}"],
                'risk_metrics': {}
            }
    
    def add_active_trade(self, trade_id: str, risk_percent: float, trade_info: Dict):
        """Add active trade to risk tracking"""
        try:
            self.active_trades[trade_id] = {
                'risk_percent': risk_percent,
                'entry_time': datetime.now(),
                'trade_info': trade_info
            }
            
            self.daily_risk_used += risk_percent
            logger.info(f"Added active trade {trade_id} with {risk_percent:.2f}% risk")
            
        except Exception as e:
            logger.error(f"Error adding active trade: {e}")
    
    def remove_active_trade(self, trade_id: str):
        """Remove active trade from risk tracking"""
        try:
            if trade_id in self.active_trades:
                trade = self.active_trades.pop(trade_id)
                self.daily_risk_used -= trade['risk_percent']
                logger.info(f"Removed active trade {trade_id}")
            
        except Exception as e:
            logger.error(f"Error removing active trade: {e}")
    
    def get_risk_summary(self, account_balance: float) -> Dict:
        """Get current risk summary"""
        try:
            self._reset_daily_risk_if_needed()
            
            return {
                'account_balance': account_balance,
                'daily_risk_used': self.daily_risk_used,
                'daily_risk_limit': self.max_daily_risk,
                'daily_risk_remaining': self.max_daily_risk - self.daily_risk_used,
                'active_trades': len(self.active_trades),
                'max_concurrent_trades': self.max_concurrent_trades,
                'risk_per_idea': self.risk_per_idea,
                'min_risk_reward': self.min_risk_reward,
                'atr_multiplier': self.atr_multiplier,
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            logger.error(f"Error getting risk summary: {e}")
            return {}
    
    def _calculate_risk_amount(self, account_balance: float, signal_confidence: float) -> float:
        """Calculate risk amount based on account balance and signal confidence"""
        try:
            # Base risk amount
            base_risk_percent = self.risk_per_idea / 100
            base_risk_amount = account_balance * base_risk_percent
            
            # Adjust for signal confidence
            confidence_adjusted_risk = base_risk_amount * signal_confidence
            
            # Ensure we don't exceed daily risk limit
            max_risk_amount = account_balance * (self.max_daily_risk / 100) - (self.daily_risk_used / 100 * account_balance)
            
            return min(confidence_adjusted_risk, max_risk_amount)
            
        except Exception as e:
            logger.error(f"Error calculating risk amount: {e}")
            return 0
    
    def _apply_position_limits(self, position_size: float, account_balance: float) -> float:
        """Apply position size limits"""
        try:
            # Minimum position size
            min_size = 0.01
            position_size = max(position_size, min_size)
            
            # Maximum position size (e.g., 10% of account balance)
            max_size_percent = 10.0
            max_size = (account_balance * max_size_percent / 100) / 0.001  # Assuming 0.001 is minimum price movement
            position_size = min(position_size, max_size)
            
            return position_size
            
        except Exception as e:
            logger.error(f"Error applying position limits: {e}")
            return 0.01
    
    def _calculate_atr(self, df: pd.DataFrame, period: int = 14) -> Optional[float]:
        """Calculate Average True Range"""
        try:
            if len(df) < period + 1:
                return None
            
            high_low = df['high'] - df['low']
            high_close = np.abs(df['high'] - df['close'].shift())
            low_close = np.abs(df['low'] - df['close'].shift())
            
            true_range = np.maximum(high_low, np.maximum(high_close, low_close))
            atr = true_range.rolling(window=period).mean().iloc[-1]
            
            return float(atr) if not pd.isna(atr) else None
            
        except Exception as e:
            logger.error(f"Error calculating ATR: {e}")
            return None
    
    def _calculate_risk_reward_ratio(self, trade_info: Dict) -> float:
        """Calculate risk-reward ratio for trade"""
        try:
            entry_price = trade_info.get('entry_price', 0)
            stop_loss = trade_info.get('stop_loss', 0)
            take_profit = trade_info.get('take_profit', 0)
            
            if entry_price <= 0 or stop_loss <= 0 or take_profit <= 0:
                return 0
            
            risk = abs(entry_price - stop_loss)
            reward = abs(take_profit - entry_price)
            
            if risk <= 0:
                return 0
            
            return reward / risk
            
        except Exception as e:
            logger.error(f"Error calculating risk-reward ratio: {e}")
            return 0
    
    def _reset_daily_risk_if_needed(self):
        """Reset daily risk tracking if new day"""
        try:
            current_time = datetime.now()
            if current_time.date() > self.daily_reset_time.date():
                self.daily_risk_used = 0.0
                self.daily_reset_time = current_time.replace(hour=0, minute=0, second=0, microsecond=0)
                logger.info("Daily risk tracking reset for new day")
                
        except Exception as e:
            logger.error(f"Error resetting daily risk: {e}")
    
    def calculate_optimal_position_size(self, account_balance: float, entry_price: float,
                                      stop_loss: float, take_profit: float,
                                      signal_confidence: float = 1.0) -> Dict:
        """Calculate optimal position size with full risk analysis"""
        try:
            # Calculate basic position size
            basic_calculation = self.calculate_position_size(account_balance, entry_price, stop_loss, signal_confidence)
            
            if basic_calculation.get('error'):
                return basic_calculation
            
            # Calculate risk-reward ratio
            risk_reward_ratio = self._calculate_risk_reward_ratio({
                'entry_price': entry_price,
                'stop_loss': stop_loss,
                'take_profit': take_profit
            })
            
            # Adjust position size based on risk-reward ratio
            if risk_reward_ratio >= self.min_risk_reward:
                # Good risk-reward, can increase position slightly
                adjustment_factor = min(1.2, 1.0 + (risk_reward_ratio - self.min_risk_reward) * 0.1)
            else:
                # Poor risk-reward, reduce position
                adjustment_factor = max(0.5, risk_reward_ratio / self.min_risk_reward)
            
            adjusted_size = basic_calculation['size'] * adjustment_factor
            adjusted_size = self._apply_position_limits(adjusted_size, account_balance)
            
            return {
                'size': round(adjusted_size, 2),
                'risk_amount': round(adjusted_size * abs(entry_price - stop_loss), 2),
                'risk_percent': round((adjusted_size * abs(entry_price - stop_loss) / account_balance) * 100, 2),
                'risk_reward_ratio': round(risk_reward_ratio, 2),
                'adjustment_factor': round(adjustment_factor, 2),
                'signal_confidence': signal_confidence
            }
            
        except Exception as e:
            logger.error(f"Error calculating optimal position size: {e}")
            return {'size': 0, 'risk_amount': 0, 'error': str(e)}
