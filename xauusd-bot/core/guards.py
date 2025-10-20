"""
Guards - Safety mechanisms
Session, spread, news, rollover filters
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, time
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class TradingGuards:
    """Trading guards for safety mechanisms"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.sessions = config.get('sessions', {})
        self.guards_config = config.get('guards', {})
        self.news_data = []
        
    def load_news_data(self, news_file: str):
        """Load news data from CSV file"""
        try:
            import pandas as pd
            df = pd.read_csv(news_file)
            self.news_data = df.to_dict('records')
            logger.info(f"Loaded {len(self.news_data)} news events")
        except Exception as e:
            logger.error(f"Error loading news data: {e}")
            self.news_data = []
    
    def check_all_guards(self, symbol: str, mt5_adapter) -> Dict[str, bool]:
        """Check all trading guards"""
        try:
            guard_results = {
                'session_filter': self.check_session_filter(),
                'spread_filter': self.check_spread_filter(symbol, mt5_adapter),
                'news_filter': self.check_news_filter(),
                'rollover_filter': self.check_rollover_filter(),
                'all_passed': True
            }
            
            # Check if all guards passed
            for guard_name, passed in guard_results.items():
                if guard_name != 'all_passed' and not passed:
                    guard_results['all_passed'] = False
                    break
            
            return guard_results
            
        except Exception as e:
            logger.error(f"Error checking guards: {e}")
            return {
                'session_filter': False,
                'spread_filter': False,
                'news_filter': False,
                'rollover_filter': False,
                'all_passed': False
            }
    
    def check_session_filter(self) -> bool:
        """Check if current time is within allowed trading sessions"""
        try:
            if not self.guards_config.get('session_filter', True):
                return True
            
            current_time = datetime.now().time()
            current_utc = datetime.utcnow().time()
            
            # Check each session
            for session_name, session_time in self.sessions.items():
                if self._is_time_in_session(current_utc, session_time):
                    logger.debug(f"Current time {current_utc} is in {session_name} session")
                    return True
            
            logger.warning(f"Current time {current_utc} is outside trading sessions")
            return False
            
        except Exception as e:
            logger.error(f"Error checking session filter: {e}")
            return False
    
    def check_spread_filter(self, symbol: str, mt5_adapter) -> bool:
        """Check if spread is within acceptable limits"""
        try:
            if not self.guards_config.get('spread_filter', True):
                return True
            
            max_spread = self.guards_config.get('max_spread', 3.0)
            current_spread = mt5_adapter.get_spread(symbol)
            
            if current_spread is None:
                logger.warning("Could not get current spread")
                return False
            
            if current_spread <= max_spread:
                logger.debug(f"Spread {current_spread} is within limit {max_spread}")
                return True
            else:
                logger.warning(f"Spread {current_spread} exceeds limit {max_spread}")
                return False
                
        except Exception as e:
            logger.error(f"Error checking spread filter: {e}")
            return False
    
    def check_news_filter(self) -> bool:
        """Check if there are high-impact news events nearby"""
        try:
            if not self.guards_config.get('news_avoidance_minutes', 30):
                return True
            
            avoidance_minutes = self.guards_config['news_avoidance_minutes']
            current_time = datetime.now()
            
            for news_event in self.news_data:
                try:
                    news_time = datetime.strptime(news_event['datetime'], '%Y-%m-%d %H:%M')
                    time_diff = abs((current_time - news_time).total_seconds() / 60)
                    
                    if time_diff <= avoidance_minutes:
                        logger.warning(f"High-impact news event nearby: {news_event['event']} at {news_time}")
                        return False
                        
                except Exception as e:
                    logger.error(f"Error parsing news event: {e}")
                    continue
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking news filter: {e}")
            return True  # Allow trading if news check fails
    
    def check_rollover_filter(self) -> bool:
        """Check if current time is around rollover"""
        try:
            if not self.guards_config.get('rollover_avoidance_minutes', 15):
                return True
            
            avoidance_minutes = self.guards_config['rollover_avoidance_minutes']
            current_time = datetime.now()
            
            # Check for rollover times (typically 00:00 server time)
            rollover_times = [
                time(0, 0),   # Midnight
                time(12, 0),  # Noon (some brokers)
            ]
            
            for rollover_time in rollover_times:
                # Create datetime objects for today and tomorrow
                today_rollover = datetime.combine(current_time.date(), rollover_time)
                tomorrow_rollover = today_rollover + timedelta(days=1)
                
                # Check if current time is within avoidance window
                if (abs((current_time - today_rollover).total_seconds() / 60) <= avoidance_minutes or
                    abs((current_time - tomorrow_rollover).total_seconds() / 60) <= avoidance_minutes):
                    logger.warning(f"Current time {current_time} is near rollover at {rollover_time}")
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking rollover filter: {e}")
            return True  # Allow trading if rollover check fails
    
    def _is_time_in_session(self, current_time: time, session_str: str) -> bool:
        """Check if current time is within session time range"""
        try:
            start_str, end_str = session_str.split('-')
            start_time = datetime.strptime(start_str, '%H:%M').time()
            end_time = datetime.strptime(end_str, '%H:%M').time()
            
            # Handle sessions that cross midnight
            if start_time <= end_time:
                return start_time <= current_time <= end_time
            else:
                return current_time >= start_time or current_time <= end_time
                
        except Exception as e:
            logger.error(f"Error parsing session time: {e}")
            return False
    
    def get_next_session_start(self) -> Optional[datetime]:
        """Get the next trading session start time"""
        try:
            current_time = datetime.utcnow()
            current_date = current_time.date()
            
            # Get all session start times for today and tomorrow
            session_starts = []
            
            for session_name, session_time in self.sessions.items():
                start_str = session_time.split('-')[0]
                start_time = datetime.strptime(start_str, '%H:%M').time()
                
                # Today's session
                today_session = datetime.combine(current_date, start_time)
                if today_session > current_time:
                    session_starts.append(today_session)
                
                # Tomorrow's session
                tomorrow_session = today_session + timedelta(days=1)
                session_starts.append(tomorrow_session)
            
            if session_starts:
                return min(session_starts)
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting next session start: {e}")
            return None
    
    def get_session_info(self) -> Dict:
        """Get current session information"""
        try:
            current_time = datetime.utcnow().time()
            
            for session_name, session_time in self.sessions.items():
                if self._is_time_in_session(current_time, session_time):
                    return {
                        'current_session': session_name,
                        'session_time': session_time,
                        'is_active': True
                    }
            
            return {
                'current_session': None,
                'session_time': None,
                'is_active': False,
                'next_session': self.get_next_session_start()
            }
            
        except Exception as e:
            logger.error(f"Error getting session info: {e}")
            return {
                'current_session': None,
                'session_time': None,
                'is_active': False
            }
    
    def get_guard_status_summary(self, symbol: str, mt5_adapter) -> Dict:
        """Get summary of all guard statuses"""
        try:
            guard_results = self.check_all_guards(symbol, mt5_adapter)
            session_info = self.get_session_info()
            
            return {
                'guards': guard_results,
                'session_info': session_info,
                'can_trade': guard_results['all_passed'],
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            logger.error(f"Error getting guard status summary: {e}")
            return {
                'guards': {'all_passed': False},
                'session_info': {'is_active': False},
                'can_trade': False,
                'timestamp': datetime.now()
            }
    
    def add_news_event(self, datetime_str: str, event: str, impact: str = 'High', 
                      currency: str = 'USD', avoid_minutes: int = 30):
        """Add a news event manually"""
        try:
            news_event = {
                'datetime': datetime_str,
                'event': event,
                'impact': impact,
                'currency': currency,
                'avoid_trading_minutes': avoid_minutes
            }
            
            self.news_data.append(news_event)
            logger.info(f"Added news event: {event} at {datetime_str}")
            
        except Exception as e:
            logger.error(f"Error adding news event: {e}")
    
    def remove_old_news(self, days: int = 7):
        """Remove news events older than specified days"""
        try:
            cutoff_date = datetime.now() - timedelta(days=days)
            original_count = len(self.news_data)
            
            self.news_data = [
                event for event in self.news_data
                if datetime.strptime(event['datetime'], '%Y-%m-%d %H:%M') > cutoff_date
            ]
            
            removed_count = original_count - len(self.news_data)
            if removed_count > 0:
                logger.info(f"Removed {removed_count} old news events")
                
        except Exception as e:
            logger.error(f"Error removing old news: {e}")
