"""
Execution Engine - 3-legs state machine
Handles order execution, TP/Trail/partial management
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class TradeState(Enum):
    """Trade execution states"""
    PENDING = "pending"
    LEG1_OPEN = "leg1_open"
    LEG2_OPEN = "leg2_open"
    LEG3_OPEN = "leg3_open"
    TP1_HIT = "tp1_hit"
    TP2_HIT = "tp2_hit"
    TRAILING = "trailing"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class ExecutionEngine:
    """3-legs execution engine with state management"""
    
    def __init__(self, mt5_adapter, config: Dict):
        self.mt5 = mt5_adapter
        self.config = config
        self.three_legs_config = config.get('three_legs', {})
        self.tp_config = config.get('take_profit', {})
        self.active_trades = {}
        self.trade_counter = 0
        
    def create_trade_plan(self, signal: Dict, symbol: str, account_balance: float) -> Optional[Dict]:
        """Create a trade plan based on signal"""
        try:
            if not signal or signal.get('type') not in ['fade', 'breakout']:
                logger.error("Invalid signal for trade plan")
                return None
            
            # Calculate position size
            position_size = self._calculate_position_size(account_balance, signal)
            if position_size <= 0:
                logger.error("Invalid position size calculated")
                return None
            
            # Calculate stop loss
            stop_loss = self._calculate_stop_loss(signal, symbol)
            if stop_loss is None:
                logger.error("Could not calculate stop loss")
                return None
            
            # Calculate take profit levels
            tp_levels = self._calculate_take_profit_levels(signal, stop_loss)
            
            # Create trade plan
            trade_id = f"trade_{self.trade_counter}_{int(datetime.now().timestamp())}"
            self.trade_counter += 1
            
            trade_plan = {
                'trade_id': trade_id,
                'symbol': symbol,
                'signal': signal,
                'direction': signal['direction'],
                'entry_price': signal['entry_price'],
                'stop_loss': stop_loss,
                'take_profit_levels': tp_levels,
                'position_size': position_size,
                'leg_sizes': self._calculate_leg_sizes(position_size),
                'leg_prices': self._calculate_leg_prices(signal['entry_price'], stop_loss),
                'state': TradeState.PENDING,
                'created_at': datetime.now(),
                'legs': {
                    'leg1': {'ticket': None, 'size': 0, 'price': 0, 'status': 'pending'},
                    'leg2': {'ticket': None, 'size': 0, 'price': 0, 'status': 'pending'},
                    'leg3': {'ticket': None, 'size': 0, 'price': 0, 'status': 'pending'}
                },
                'tps': {
                    'tp1': {'ticket': None, 'size': 0, 'status': 'pending'},
                    'tp2': {'ticket': None, 'size': 0, 'status': 'pending'}
                },
                'trailing': {
                    'enabled': False,
                    'start_price': None,
                    'current_stop': stop_loss
                }
            }
            
            return trade_plan
            
        except Exception as e:
            logger.error(f"Error creating trade plan: {e}")
            return None
    
    def execute_trade(self, trade_plan: Dict) -> bool:
        """Execute the trade plan"""
        try:
            if not self.three_legs_config.get('enabled', True):
                # Execute single position
                return self._execute_single_position(trade_plan)
            else:
                # Execute 3-legs strategy
                return self._execute_three_legs(trade_plan)
                
        except Exception as e:
            logger.error(f"Error executing trade: {e}")
            return False
    
    def _execute_single_position(self, trade_plan: Dict) -> bool:
        """Execute single position (non-3-legs)"""
        try:
            symbol = trade_plan['symbol']
            direction = trade_plan['direction']
            size = trade_plan['position_size']
            entry_price = trade_plan['entry_price']
            stop_loss = trade_plan['stop_loss']
            tp1_price = trade_plan['take_profit_levels']['tp1']
            
            # Create order request
            order_type = self.mt5.ORDER_TYPE_BUY if direction == 'buy' else self.mt5.ORDER_TYPE_SELL
            
            request = {
                "action": self.mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": size,
                "type": order_type,
                "price": entry_price,
                "sl": stop_loss,
                "tp": tp1_price,
                "comment": f"Single_{trade_plan['trade_id']}",
                "type_time": self.mt5.ORDER_TIME_GTC,
                "type_filling": self.mt5.ORDER_FILLING_IOC,
            }
            
            result = self.mt5.order_send(request)
            if result:
                trade_plan['legs']['leg1']['ticket'] = result['order']
                trade_plan['legs']['leg1']['size'] = size
                trade_plan['legs']['leg1']['price'] = entry_price
                trade_plan['legs']['leg1']['status'] = 'filled'
                trade_plan['state'] = TradeState.LEG1_OPEN
                
                self.active_trades[trade_plan['trade_id']] = trade_plan
                logger.info(f"Single position executed: {trade_plan['trade_id']}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error executing single position: {e}")
            return False
    
    def _execute_three_legs(self, trade_plan: Dict) -> bool:
        """Execute 3-legs strategy"""
        try:
            symbol = trade_plan['symbol']
            direction = trade_plan['direction']
            leg_sizes = trade_plan['leg_sizes']
            leg_prices = trade_plan['leg_prices']
            stop_loss = trade_plan['stop_loss']
            
            # Execute Leg 1
            leg1_result = self._execute_leg(symbol, direction, leg_sizes['leg1'], 
                                          leg_prices['leg1'], stop_loss, 
                                          f"Leg1_{trade_plan['trade_id']}")
            
            if leg1_result:
                trade_plan['legs']['leg1'] = leg1_result
                trade_plan['state'] = TradeState.LEG1_OPEN
                self.active_trades[trade_plan['trade_id']] = trade_plan
                logger.info(f"Leg 1 executed: {trade_plan['trade_id']}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error executing 3-legs: {e}")
            return False
    
    def _execute_leg(self, symbol: str, direction: str, size: float, 
                    price: float, stop_loss: float, comment: str) -> Optional[Dict]:
        """Execute a single leg"""
        try:
            order_type = self.mt5.ORDER_TYPE_BUY if direction == 'buy' else self.mt5.ORDER_TYPE_SELL
            
            request = {
                "action": self.mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": size,
                "type": order_type,
                "price": price,
                "sl": stop_loss,
                "comment": comment,
                "type_time": self.mt5.ORDER_TIME_GTC,
                "type_filling": self.mt5.ORDER_FILLING_IOC,
            }
            
            result = self.mt5.order_send(request)
            if result:
                return {
                    'ticket': result['order'],
                    'size': size,
                    'price': price,
                    'status': 'filled'
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error executing leg: {e}")
            return None
    
    def update_trade_state(self, trade_id: str) -> bool:
        """Update trade state based on current market conditions"""
        try:
            if trade_id not in self.active_trades:
                return False
            
            trade = self.active_trades[trade_id]
            current_state = trade['state']
            
            # Get current price
            current_price = self._get_current_price(trade['symbol'])
            if current_price is None:
                return False
            
            # Check for TP1 hit
            if current_state == TradeState.LEG1_OPEN and self._check_tp1_hit(trade, current_price):
                self._handle_tp1_hit(trade)
            
            # Check for TP2 hit
            elif current_state == TradeState.TP1_HIT and self._check_tp2_hit(trade, current_price):
                self._handle_tp2_hit(trade)
            
            # Check for trailing stop
            elif current_state == TradeState.TP1_HIT and self.tp_config.get('trail_after_tp1', True):
                self._update_trailing_stop(trade, current_price)
            
            # Check for stop loss hit
            if self._check_stop_loss_hit(trade, current_price):
                self._handle_stop_loss_hit(trade)
            
            return True
            
        except Exception as e:
            logger.error(f"Error updating trade state: {e}")
            return False
    
    def _check_tp1_hit(self, trade: Dict, current_price: float) -> bool:
        """Check if TP1 has been hit"""
        try:
            tp1_price = trade['take_profit_levels']['tp1']
            direction = trade['direction']
            
            if direction == 'buy':
                return current_price >= tp1_price
            else:
                return current_price <= tp1_price
                
        except Exception as e:
            logger.error(f"Error checking TP1 hit: {e}")
            return False
    
    def _check_tp2_hit(self, trade: Dict, current_price: float) -> bool:
        """Check if TP2 has been hit"""
        try:
            tp2_price = trade['take_profit_levels']['tp2']
            direction = trade['direction']
            
            if direction == 'buy':
                return current_price >= tp2_price
            else:
                return current_price <= tp2_price
                
        except Exception as e:
            logger.error(f"Error checking TP2 hit: {e}")
            return False
    
    def _check_stop_loss_hit(self, trade: Dict, current_price: float) -> bool:
        """Check if stop loss has been hit"""
        try:
            stop_loss = trade['trailing']['current_stop']
            direction = trade['direction']
            
            if direction == 'buy':
                return current_price <= stop_loss
            else:
                return current_price >= stop_loss
                
        except Exception as e:
            logger.error(f"Error checking stop loss hit: {e}")
            return False
    
    def _handle_tp1_hit(self, trade: Dict):
        """Handle TP1 hit - close partial position and start trailing"""
        try:
            # Close 50% of position at TP1
            tp1_percent = self.tp_config.get('tp1_percent', 0.5)
            total_size = sum(leg['size'] for leg in trade['legs'].values() if leg['status'] == 'filled')
            close_size = total_size * tp1_percent
            
            # Close partial position
            for leg_name, leg in trade['legs'].items():
                if leg['status'] == 'filled' and close_size > 0:
                    close_leg_size = min(leg['size'], close_size)
                    result = self.mt5.order_close(leg['ticket'], close_leg_size)
                    
                    if result:
                        leg['size'] -= close_leg_size
                        close_size -= close_leg_size
                        
                        if leg['size'] <= 0:
                            leg['status'] = 'closed'
            
            # Update state
            trade['state'] = TradeState.TP1_HIT
            trade['trailing']['enabled'] = True
            trade['trailing']['start_price'] = trade['take_profit_levels']['tp1']
            
            logger.info(f"TP1 hit for trade: {trade['trade_id']}")
            
        except Exception as e:
            logger.error(f"Error handling TP1 hit: {e}")
    
    def _handle_tp2_hit(self, trade: Dict):
        """Handle TP2 hit - close remaining position"""
        try:
            # Close all remaining positions
            for leg_name, leg in trade['legs'].items():
                if leg['status'] == 'filled' and leg['size'] > 0:
                    result = self.mt5.order_close(leg['ticket'], leg['size'])
                    
                    if result:
                        leg['status'] = 'closed'
                        leg['size'] = 0
            
            # Update state
            trade['state'] = TradeState.TP2_HIT
            logger.info(f"TP2 hit for trade: {trade['trade_id']}")
            
        except Exception as e:
            logger.error(f"Error handling TP2 hit: {e}")
    
    def _handle_stop_loss_hit(self, trade: Dict):
        """Handle stop loss hit - close all positions"""
        try:
            # Close all positions
            for leg_name, leg in trade['legs'].items():
                if leg['status'] == 'filled' and leg['size'] > 0:
                    result = self.mt5.order_close(leg['ticket'], leg['size'])
                    
                    if result:
                        leg['status'] = 'closed'
                        leg['size'] = 0
            
            # Update state
            trade['state'] = TradeState.CLOSED
            logger.info(f"Stop loss hit for trade: {trade['trade_id']}")
            
        except Exception as e:
            logger.error(f"Error handling stop loss hit: {e}")
    
    def _update_trailing_stop(self, trade: Dict, current_price: float):
        """Update trailing stop"""
        try:
            if not trade['trailing']['enabled']:
                return
            
            direction = trade['direction']
            atr_multiplier = self.tp_config.get('trail_atr_multiplier', 1.5)
            
            # Calculate new trailing stop
            if direction == 'buy':
                new_stop = current_price - (trade.get('atr', 0.001) * atr_multiplier)
                if new_stop > trade['trailing']['current_stop']:
                    trade['trailing']['current_stop'] = new_stop
            else:
                new_stop = current_price + (trade.get('atr', 0.001) * atr_multiplier)
                if new_stop < trade['trailing']['current_stop']:
                    trade['trailing']['current_stop'] = new_stop
            
            # Update stop loss on all open positions
            for leg_name, leg in trade['legs'].items():
                if leg['status'] == 'filled' and leg['size'] > 0:
                    self.mt5.order_modify(leg['ticket'], {'sl': trade['trailing']['current_stop']})
            
        except Exception as e:
            logger.error(f"Error updating trailing stop: {e}")
    
    def _calculate_position_size(self, account_balance: float, signal: Dict) -> float:
        """Calculate position size based on risk management"""
        try:
            # This would typically use risk management module
            # For now, using a simple calculation
            risk_per_idea = 0.5  # 0.5% of account
            risk_amount = account_balance * (risk_per_idea / 100)
            
            # Estimate stop loss distance (this should be calculated properly)
            stop_distance = 0.001  # Placeholder
            
            if stop_distance > 0:
                position_size = risk_amount / stop_distance
                return round(position_size, 2)
            
            return 0.01  # Minimum size
            
        except Exception as e:
            logger.error(f"Error calculating position size: {e}")
            return 0.01
    
    def _calculate_stop_loss(self, signal: Dict, symbol: str) -> Optional[float]:
        """Calculate stop loss level"""
        try:
            # This should use ATR and signal levels
            # For now, using a simple calculation
            entry_price = signal['entry_price']
            direction = signal['direction']
            
            # Simple stop loss calculation (should be improved)
            stop_distance = 0.002  # 20 pips for XAUUSD
            
            if direction == 'buy':
                return entry_price - stop_distance
            else:
                return entry_price + stop_distance
                
        except Exception as e:
            logger.error(f"Error calculating stop loss: {e}")
            return None
    
    def _calculate_take_profit_levels(self, signal: Dict, stop_loss: float) -> Dict:
        """Calculate take profit levels"""
        try:
            entry_price = signal['entry_price']
            direction = signal['direction']
            stop_distance = abs(entry_price - stop_loss)
            
            tp1_rr = self.tp_config.get('tp1_rr', 1.0)
            tp2_rr = self.tp_config.get('tp2_rr', 2.0)
            
            if direction == 'buy':
                tp1 = entry_price + (stop_distance * tp1_rr)
                tp2 = entry_price + (stop_distance * tp2_rr)
            else:
                tp1 = entry_price - (stop_distance * tp1_rr)
                tp2 = entry_price - (stop_distance * tp2_rr)
            
            return {
                'tp1': tp1,
                'tp2': tp2
            }
            
        except Exception as e:
            logger.error(f"Error calculating take profit levels: {e}")
            return {'tp1': None, 'tp2': None}
    
    def _calculate_leg_sizes(self, total_size: float) -> Dict:
        """Calculate sizes for each leg"""
        try:
            leg1_size = total_size * self.three_legs_config.get('leg1_size', 0.3)
            leg2_size = total_size * self.three_legs_config.get('leg2_size', 0.4)
            leg3_size = total_size * self.three_legs_config.get('leg3_size', 0.3)
            
            return {
                'leg1': round(leg1_size, 2),
                'leg2': round(leg2_size, 2),
                'leg3': round(leg3_size, 2)
            }
            
        except Exception as e:
            logger.error(f"Error calculating leg sizes: {e}")
            return {'leg1': 0.01, 'leg2': 0.01, 'leg3': 0.01}
    
    def _calculate_leg_prices(self, entry_price: float, stop_loss: float) -> Dict:
        """Calculate entry prices for each leg"""
        try:
            leg_spacing = self.three_legs_config.get('leg_spacing', 0.5)
            stop_distance = abs(entry_price - stop_loss)
            leg_distance = stop_distance * leg_spacing
            
            # For fade strategy, legs are typically at the same level
            # For breakout, legs might be at different levels
            return {
                'leg1': entry_price,
                'leg2': entry_price,
                'leg3': entry_price
            }
            
        except Exception as e:
            logger.error(f"Error calculating leg prices: {e}")
            return {'leg1': entry_price, 'leg2': entry_price, 'leg3': entry_price}
    
    def _get_current_price(self, symbol: str) -> Optional[float]:
        """Get current price for symbol"""
        try:
            prices = self.mt5.get_current_price(symbol)
            if prices:
                return (prices[0] + prices[1]) / 2  # Average of bid/ask
            return None
            
        except Exception as e:
            logger.error(f"Error getting current price: {e}")
            return None
