"""
Logger - Trade logging and state management
Handles trades.csv, state.json, and deal synchronization
"""

import pandas as pd
import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class TradeLogger:
    """Trade logging and state management system"""
    
    def __init__(self, logs_dir: str = "logs"):
        self.logs_dir = logs_dir
        self.trades_file = os.path.join(logs_dir, "trades.csv")
        self.state_file = os.path.join(logs_dir, "state.json")
        
        # Ensure logs directory exists
        os.makedirs(logs_dir, exist_ok=True)
        
        # Initialize files if they don't exist
        self._initialize_files()
        
        # Load current state
        self.state = self._load_state()
    
    def _initialize_files(self):
        """Initialize log files if they don't exist"""
        try:
            # Initialize trades.csv
            if not os.path.exists(self.trades_file):
                trades_df = pd.DataFrame(columns=[
                    'timestamp', 'trade_id', 'symbol', 'direction', 'entry_price',
                    'stop_loss', 'take_profit', 'size', 'exit_price', 'exit_reason',
                    'pnl', 'pnl_percent', 'duration_minutes', 'confidence',
                    'signal_type', 'legs_executed', 'max_drawdown', 'max_profit'
                ])
                trades_df.to_csv(self.trades_file, index=False)
                logger.info(f"Initialized trades log: {self.trades_file}")
            
            # Initialize state.json
            if not os.path.exists(self.state_file):
                initial_state = {
                    'last_deal_id': 0,
                    'today_r': 0.0,
                    'daily_trades': 0,
                    'daily_pnl': 0.0,
                    'last_reset_date': datetime.now().strftime('%Y-%m-%d'),
                    'active_trades': {},
                    'idea_states': {},
                    'last_sync_time': None
                }
                self._save_state(initial_state)
                logger.info(f"Initialized state file: {self.state_file}")
                
        except Exception as e:
            logger.error(f"Error initializing log files: {e}")
    
    def log_trade_entry(self, trade_info: Dict) -> bool:
        """Log trade entry"""
        try:
            trade_data = {
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'trade_id': trade_info.get('trade_id', ''),
                'symbol': trade_info.get('symbol', ''),
                'direction': trade_info.get('direction', ''),
                'entry_price': trade_info.get('entry_price', 0),
                'stop_loss': trade_info.get('stop_loss', 0),
                'take_profit': trade_info.get('take_profit', 0),
                'size': trade_info.get('size', 0),
                'exit_price': None,
                'exit_reason': None,
                'pnl': None,
                'pnl_percent': None,
                'duration_minutes': None,
                'confidence': trade_info.get('confidence', 0),
                'signal_type': trade_info.get('signal_type', ''),
                'legs_executed': trade_info.get('legs_executed', 1),
                'max_drawdown': 0,
                'max_profit': 0
            }
            
            # Append to CSV
            trade_df = pd.DataFrame([trade_data])
            trade_df.to_csv(self.trades_file, mode='a', header=False, index=False)
            
            # Update state
            self.state['active_trades'][trade_info['trade_id']] = {
                'entry_time': datetime.now().isoformat(),
                'entry_data': trade_data
            }
            self.state['daily_trades'] += 1
            self._save_state(self.state)
            
            logger.info(f"Logged trade entry: {trade_info['trade_id']}")
            return True
            
        except Exception as e:
            logger.error(f"Error logging trade entry: {e}")
            return False
    
    def log_trade_exit(self, trade_id: str, exit_price: float, exit_reason: str, 
                      pnl: float = None) -> bool:
        """Log trade exit"""
        try:
            # Update CSV file
            trades_df = pd.read_csv(self.trades_file)
            trade_mask = trades_df['trade_id'] == trade_id
            
            if not trade_mask.any():
                logger.error(f"Trade {trade_id} not found in log")
                return False
            
            # Calculate additional metrics
            entry_time = pd.to_datetime(trades_df.loc[trade_mask, 'timestamp'].iloc[0])
            exit_time = datetime.now()
            duration_minutes = (exit_time - entry_time).total_seconds() / 60
            
            entry_price = trades_df.loc[trade_mask, 'entry_price'].iloc[0]
            pnl_percent = ((exit_price - entry_price) / entry_price * 100) if entry_price > 0 else 0
            
            # Update trade record
            trades_df.loc[trade_mask, 'exit_price'] = exit_price
            trades_df.loc[trade_mask, 'exit_reason'] = exit_reason
            trades_df.loc[trade_mask, 'pnl'] = pnl if pnl is not None else (exit_price - entry_price) * trades_df.loc[trade_mask, 'size'].iloc[0]
            trades_df.loc[trade_mask, 'pnl_percent'] = pnl_percent
            trades_df.loc[trade_mask, 'duration_minutes'] = duration_minutes
            
            # Save updated CSV
            trades_df.to_csv(self.trades_file, index=False)
            
            # Update state
            if trade_id in self.state['active_trades']:
                trade_pnl = trades_df.loc[trade_mask, 'pnl'].iloc[0]
                self.state['daily_pnl'] += trade_pnl
                self.state['today_r'] += abs(trade_pnl)  # Add to daily R
                del self.state['active_trades'][trade_id]
                self._save_state(self.state)
            
            logger.info(f"Logged trade exit: {trade_id} - {exit_reason}")
            return True
            
        except Exception as e:
            logger.error(f"Error logging trade exit: {e}")
            return False
    
    def log_trade_update(self, trade_id: str, update_type: str, update_data: Dict) -> bool:
        """Log trade update (TP hit, trailing stop, etc.)"""
        try:
            # Create update log entry
            update_log = {
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'trade_id': trade_id,
                'update_type': update_type,
                'update_data': json.dumps(update_data)
            }
            
            # Append to a separate updates log file
            updates_file = os.path.join(self.logs_dir, f"updates_{datetime.now().strftime('%Y-%m-%d')}.csv")
            
            if not os.path.exists(updates_file):
                updates_df = pd.DataFrame(columns=['timestamp', 'trade_id', 'update_type', 'update_data'])
            else:
                updates_df = pd.read_csv(updates_file)
            
            updates_df = pd.concat([updates_df, pd.DataFrame([update_log])], ignore_index=True)
            updates_df.to_csv(updates_file, index=False)
            
            logger.info(f"Logged trade update: {trade_id} - {update_type}")
            return True
            
        except Exception as e:
            logger.error(f"Error logging trade update: {e}")
            return False
    
    def sync_with_deals(self, deals: List[Dict]) -> bool:
        """Synchronize with MT5 deals"""
        try:
            if not deals:
                return True
            
            last_deal_id = self.state.get('last_deal_id', 0)
            new_deals = [deal for deal in deals if deal.get('ticket', 0) > last_deal_id]
            
            if not new_deals:
                return True
            
            # Process new deals
            for deal in new_deals:
                self._process_deal(deal)
            
            # Update last deal ID
            if new_deals:
                self.state['last_deal_id'] = max(deal.get('ticket', 0) for deal in new_deals)
                self.state['last_sync_time'] = datetime.now().isoformat()
                self._save_state(self.state)
            
            logger.info(f"Synchronized {len(new_deals)} new deals")
            return True
            
        except Exception as e:
            logger.error(f"Error syncing with deals: {e}")
            return False
    
    def _process_deal(self, deal: Dict):
        """Process individual deal"""
        try:
            deal_type = deal.get('type', 0)
            deal_entry = deal.get('entry', 0)
            symbol = deal.get('symbol', '')
            volume = deal.get('volume', 0)
            price = deal.get('price', 0)
            profit = deal.get('profit', 0)
            
            # Determine if this is an entry or exit
            if deal_entry == 0:  # Entry
                self._log_deal_entry(deal)
            else:  # Exit
                self._log_deal_exit(deal)
                
        except Exception as e:
            logger.error(f"Error processing deal: {e}")
    
    def _log_deal_entry(self, deal: Dict):
        """Log deal entry"""
        try:
            # This would match with existing trade records
            # For now, just log the deal
            logger.debug(f"Deal entry: {deal}")
            
        except Exception as e:
            logger.error(f"Error logging deal entry: {e}")
    
    def _log_deal_exit(self, deal: Dict):
        """Log deal exit"""
        try:
            # This would match with existing trade records
            # For now, just log the deal
            logger.debug(f"Deal exit: {deal}")
            
        except Exception as e:
            logger.error(f"Error logging deal exit: {e}")
    
    def get_trading_stats(self, days: int = 30) -> Dict:
        """Get trading statistics"""
        try:
            trades_df = pd.read_csv(self.trades_file)
            
            if trades_df.empty:
                return self._get_empty_stats()
            
            # Filter by date range
            trades_df['timestamp'] = pd.to_datetime(trades_df['timestamp'])
            cutoff_date = datetime.now() - timedelta(days=days)
            recent_trades = trades_df[trades_df['timestamp'] >= cutoff_date]
            
            if recent_trades.empty:
                return self._get_empty_stats()
            
            # Calculate statistics
            total_trades = len(recent_trades)
            completed_trades = recent_trades.dropna(subset=['exit_price'])
            
            if completed_trades.empty:
                return {
                    'total_trades': total_trades,
                    'completed_trades': 0,
                    'winning_trades': 0,
                    'losing_trades': 0,
                    'win_rate': 0,
                    'total_pnl': 0,
                    'avg_pnl': 0,
                    'max_drawdown': 0,
                    'avg_duration': 0,
                    'today_r': self.state.get('today_r', 0),
                    'daily_trades': self.state.get('daily_trades', 0),
                    'daily_pnl': self.state.get('daily_pnl', 0)
                }
            
            winning_trades = completed_trades[completed_trades['pnl'] > 0]
            losing_trades = completed_trades[completed_trades['pnl'] <= 0]
            
            stats = {
                'total_trades': total_trades,
                'completed_trades': len(completed_trades),
                'winning_trades': len(winning_trades),
                'losing_trades': len(losing_trades),
                'win_rate': (len(winning_trades) / len(completed_trades) * 100) if completed_trades else 0,
                'total_pnl': completed_trades['pnl'].sum(),
                'avg_pnl': completed_trades['pnl'].mean(),
                'max_drawdown': completed_trades['pnl'].min(),
                'avg_duration': completed_trades['duration_minutes'].mean(),
                'today_r': self.state.get('today_r', 0),
                'daily_trades': self.state.get('daily_trades', 0),
                'daily_pnl': self.state.get('daily_pnl', 0)
            }
            
            return stats
            
        except Exception as e:
            logger.error(f"Error getting trading stats: {e}")
            return self._get_empty_stats()
    
    def _get_empty_stats(self) -> Dict:
        """Get empty statistics structure"""
        return {
            'total_trades': 0,
            'completed_trades': 0,
            'winning_trades': 0,
            'losing_trades': 0,
            'win_rate': 0,
            'total_pnl': 0,
            'avg_pnl': 0,
            'max_drawdown': 0,
            'avg_duration': 0,
            'today_r': self.state.get('today_r', 0),
            'daily_trades': self.state.get('daily_trades', 0),
            'daily_pnl': self.state.get('daily_pnl', 0)
        }
    
    def reset_daily_stats(self):
        """Reset daily statistics"""
        try:
            current_date = datetime.now().strftime('%Y-%m-%d')
            
            if self.state.get('last_reset_date') != current_date:
                self.state['today_r'] = 0.0
                self.state['daily_trades'] = 0
                self.state['daily_pnl'] = 0.0
                self.state['last_reset_date'] = current_date
                self._save_state(self.state)
                
                logger.info("Daily statistics reset")
                
        except Exception as e:
            logger.error(f"Error resetting daily stats: {e}")
    
    def _load_state(self) -> Dict:
        """Load state from JSON file"""
        try:
            if os.path.exists(self.state_file):
                with open(self.state_file, 'r') as f:
                    return json.load(f)
            return {}
        except Exception as e:
            logger.error(f"Error loading state: {e}")
            return {}
    
    def _save_state(self, state: Dict):
        """Save state to JSON file"""
        try:
            with open(self.state_file, 'w') as f:
                json.dump(state, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving state: {e}")
    
    def get_active_trades(self) -> Dict:
        """Get currently active trades"""
        return self.state.get('active_trades', {})
    
    def update_idea_state(self, idea_id: str, state_data: Dict):
        """Update idea state"""
        try:
            if 'idea_states' not in self.state:
                self.state['idea_states'] = {}
            
            self.state['idea_states'][idea_id] = {
                'last_update': datetime.now().isoformat(),
                'data': state_data
            }
            
            self._save_state(self.state)
            
        except Exception as e:
            logger.error(f"Error updating idea state: {e}")
    
    def get_idea_state(self, idea_id: str) -> Optional[Dict]:
        """Get idea state"""
        try:
            return self.state.get('idea_states', {}).get(idea_id)
        except Exception as e:
            logger.error(f"Error getting idea state: {e}")
            return None
