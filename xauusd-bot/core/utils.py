"""
Utility Functions
Time handling, ATR calculations, and helper functions
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
import pytz
from typing import Dict, List, Optional, Tuple, Union
import logging

logger = logging.getLogger(__name__)


class TimeUtils:
    """Time utility functions"""
    
    @staticmethod
    def get_current_utc_time() -> datetime:
        """Get current UTC time"""
        return datetime.now(timezone.utc)
    
    @staticmethod
    def get_current_server_time() -> datetime:
        """Get current server time (assuming UTC for MT5)"""
        return datetime.now(timezone.utc)
    
    @staticmethod
    def convert_timezone(dt: datetime, from_tz: str, to_tz: str) -> datetime:
        """Convert datetime between timezones"""
        try:
            from_timezone = pytz.timezone(from_tz)
            to_timezone = pytz.timezone(to_tz)
            
            if dt.tzinfo is None:
                dt = from_timezone.localize(dt)
            
            return dt.astimezone(to_timezone)
        except Exception as e:
            logger.error(f"Error converting timezone: {e}")
            return dt
    
    @staticmethod
    def is_trading_session(current_time: datetime, session_config: Dict) -> bool:
        """Check if current time is within trading session"""
        try:
            current_utc = current_time.utctimetuple()
            current_time_only = time(current_utc.tm_hour, current_utc.tm_min)
            
            for session_name, session_time in session_config.items():
                start_str, end_str = session_time.split('-')
                start_time = datetime.strptime(start_str, '%H:%M').time()
                end_time = datetime.strptime(end_str, '%H:%M').time()
                
                # Handle sessions that cross midnight
                if start_time <= end_time:
                    if start_time <= current_time_only <= end_time:
                        return True
                else:
                    if current_time_only >= start_time or current_time_only <= end_time:
                        return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking trading session: {e}")
            return False
    
    @staticmethod
    def get_next_session_start(session_config: Dict) -> Optional[datetime]:
        """Get next trading session start time"""
        try:
            current_time = datetime.now(timezone.utc)
            current_date = current_time.date()
            
            session_starts = []
            
            for session_name, session_time in session_config.items():
                start_str = session_time.split('-')[0]
                start_time = datetime.strptime(start_str, '%H:%M').time()
                
                # Today's session
                today_session = datetime.combine(current_date, start_time, timezone.utc)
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


class ATRCalculator:
    """ATR (Average True Range) calculation utilities"""
    
    @staticmethod
    def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calculate Average True Range"""
        try:
            if len(df) < period + 1:
                logger.warning("Insufficient data for ATR calculation")
                return pd.Series(dtype=float)
            
            high_low = df['high'] - df['low']
            high_close = np.abs(df['high'] - df['close'].shift())
            low_close = np.abs(df['low'] - df['close'].shift())
            
            true_range = np.maximum(high_low, np.maximum(high_close, low_close))
            atr = true_range.rolling(window=period).mean()
            
            return atr
            
        except Exception as e:
            logger.error(f"Error calculating ATR: {e}")
            return pd.Series(dtype=float)
    
    @staticmethod
    def calculate_atr_percentile(df: pd.DataFrame, period: int = 14, percentile: float = 50) -> float:
        """Calculate ATR percentile"""
        try:
            atr = ATRCalculator.calculate_atr(df, period)
            if atr.empty:
                return 0.0
            
            return float(atr.quantile(percentile / 100))
            
        except Exception as e:
            logger.error(f"Error calculating ATR percentile: {e}")
            return 0.0
    
    @staticmethod
    def get_current_atr(df: pd.DataFrame, period: int = 14) -> float:
        """Get current ATR value"""
        try:
            atr = ATRCalculator.calculate_atr(df, period)
            if atr.empty:
                return 0.0
            
            return float(atr.iloc[-1])
            
        except Exception as e:
            logger.error(f"Error getting current ATR: {e}")
            return 0.0


class PriceUtils:
    """Price calculation utilities"""
    
    @staticmethod
    def calculate_pips(price1: float, price2: float, symbol: str = "XAUUSD") -> float:
        """Calculate pips between two prices"""
        try:
            if symbol.startswith("XAU") or symbol.startswith("GOLD"):
                # For gold, 1 pip = 0.01
                return abs(price1 - price2) * 100
            else:
                # For forex pairs, 1 pip = 0.0001 (or 0.01 for JPY pairs)
                if "JPY" in symbol:
                    return abs(price1 - price2) * 100
                else:
                    return abs(price1 - price2) * 10000
                    
        except Exception as e:
            logger.error(f"Error calculating pips: {e}")
            return 0.0
    
    @staticmethod
    def calculate_percentage_change(old_price: float, new_price: float) -> float:
        """Calculate percentage change between prices"""
        try:
            if old_price == 0:
                return 0.0
            return ((new_price - old_price) / old_price) * 100
        except Exception as e:
            logger.error(f"Error calculating percentage change: {e}")
            return 0.0
    
    @staticmethod
    def round_to_pip(price: float, symbol: str = "XAUUSD", pip_precision: int = 2) -> float:
        """Round price to pip precision"""
        try:
            if symbol.startswith("XAU") or symbol.startswith("GOLD"):
                # For gold, round to 0.01
                return round(price, 2)
            else:
                # For forex pairs
                if "JPY" in symbol:
                    return round(price, 2)
                else:
                    return round(price, 4)
                    
        except Exception as e:
            logger.error(f"Error rounding to pip: {e}")
            return price


class DataUtils:
    """Data manipulation utilities"""
    
    @staticmethod
    def resample_data(df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
        """Resample data to different timeframe"""
        try:
            if df.empty:
                return df
            
            # Define resampling rules
            resample_rules = {
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'tick_volume': 'sum',
                'spread': 'mean',
                'real_volume': 'sum'
            }
            
            # Resample data
            resampled = df.resample(timeframe).agg(resample_rules)
            
            # Remove any NaN values
            resampled = resampled.dropna()
            
            return resampled
            
        except Exception as e:
            logger.error(f"Error resampling data: {e}")
            return df
    
    @staticmethod
    def clean_data(df: pd.DataFrame) -> pd.DataFrame:
        """Clean and validate OHLC data"""
        try:
            if df.empty:
                return df
            
            # Remove rows with invalid prices
            df = df[(df['high'] > 0) & (df['low'] > 0) & (df['open'] > 0) & (df['close'] > 0)]
            
            # Ensure high >= low
            df = df[df['high'] >= df['low']]
            
            # Ensure high >= max(open, close) and low <= min(open, close)
            df = df[df['high'] >= df[['open', 'close']].max(axis=1)]
            df = df[df['low'] <= df[['open', 'close']].min(axis=1)]
            
            # Remove duplicate timestamps
            df = df[~df.index.duplicated(keep='last')]
            
            # Sort by timestamp
            df = df.sort_index()
            
            return df
            
        except Exception as e:
            logger.error(f"Error cleaning data: {e}")
            return df
    
    @staticmethod
    def add_technical_indicators(df: pd.DataFrame) -> pd.DataFrame:
        """Add common technical indicators to dataframe"""
        try:
            if df.empty:
                return df
            
            # Add ATR
            df['atr_14'] = ATRCalculator.calculate_atr(df, 14)
            
            # Add moving averages
            df['sma_20'] = df['close'].rolling(window=20).mean()
            df['ema_20'] = df['close'].ewm(span=20).mean()
            
            # Add RSI
            df['rsi_14'] = DataUtils._calculate_rsi(df['close'], 14)
            
            # Add Bollinger Bands
            bb_period = 20
            bb_std = 2
            df['bb_middle'] = df['close'].rolling(window=bb_period).mean()
            bb_std_dev = df['close'].rolling(window=bb_period).std()
            df['bb_upper'] = df['bb_middle'] + (bb_std_dev * bb_std)
            df['bb_lower'] = df['bb_middle'] - (bb_std_dev * bb_std)
            
            return df
            
        except Exception as e:
            logger.error(f"Error adding technical indicators: {e}")
            return df
    
    @staticmethod
    def _calculate_rsi(prices: pd.Series, period: int = 14) -> pd.Series:
        """Calculate RSI indicator"""
        try:
            delta = prices.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
            
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            
            return rsi
            
        except Exception as e:
            logger.error(f"Error calculating RSI: {e}")
            return pd.Series(dtype=float)


class ValidationUtils:
    """Data validation utilities"""
    
    @staticmethod
    def validate_ohlc_data(df: pd.DataFrame) -> Tuple[bool, List[str]]:
        """Validate OHLC data integrity"""
        errors = []
        
        try:
            if df.empty:
                errors.append("DataFrame is empty")
                return False, errors
            
            # Check required columns
            required_columns = ['open', 'high', 'low', 'close']
            missing_columns = [col for col in required_columns if col not in df.columns]
            if missing_columns:
                errors.append(f"Missing required columns: {missing_columns}")
            
            # Check for negative prices
            for col in required_columns:
                if col in df.columns and (df[col] <= 0).any():
                    errors.append(f"Negative or zero prices found in {col}")
            
            # Check high >= low
            if 'high' in df.columns and 'low' in df.columns:
                if (df['high'] < df['low']).any():
                    errors.append("High prices lower than low prices found")
            
            # Check high >= max(open, close)
            if all(col in df.columns for col in ['high', 'open', 'close']):
                if (df['high'] < df[['open', 'close']].max(axis=1)).any():
                    errors.append("High prices lower than max(open, close) found")
            
            # Check low <= min(open, close)
            if all(col in df.columns for col in ['low', 'open', 'close']):
                if (df['low'] > df[['open', 'close']].min(axis=1)).any():
                    errors.append("Low prices higher than min(open, close) found")
            
            # Check for NaN values
            if df.isnull().any().any():
                errors.append("NaN values found in data")
            
            return len(errors) == 0, errors
            
        except Exception as e:
            errors.append(f"Validation error: {str(e)}")
            return False, errors
    
    @staticmethod
    def validate_trade_parameters(trade_params: Dict) -> Tuple[bool, List[str]]:
        """Validate trade parameters"""
        errors = []
        
        try:
            # Check required parameters
            required_params = ['symbol', 'direction', 'entry_price', 'stop_loss', 'size']
            missing_params = [param for param in required_params if param not in trade_params]
            if missing_params:
                errors.append(f"Missing required parameters: {missing_params}")
            
            # Validate direction
            if 'direction' in trade_params:
                if trade_params['direction'] not in ['buy', 'sell']:
                    errors.append("Invalid direction. Must be 'buy' or 'sell'")
            
            # Validate prices
            price_params = ['entry_price', 'stop_loss', 'take_profit']
            for param in price_params:
                if param in trade_params:
                    if trade_params[param] <= 0:
                        errors.append(f"Invalid {param}: must be positive")
            
            # Validate size
            if 'size' in trade_params:
                if trade_params['size'] <= 0:
                    errors.append("Invalid size: must be positive")
            
            return len(errors) == 0, errors
            
        except Exception as e:
            errors.append(f"Validation error: {str(e)}")
            return False, errors


class ConfigUtils:
    """Configuration utilities"""
    
    @staticmethod
    def load_yaml_config(file_path: str) -> Dict:
        """Load YAML configuration file"""
        try:
            import yaml
            with open(file_path, 'r', encoding='utf-8') as file:
                return yaml.safe_load(file)
        except Exception as e:
            logger.error(f"Error loading YAML config: {e}")
            return {}
    
    @staticmethod
    def save_yaml_config(config: Dict, file_path: str) -> bool:
        """Save configuration to YAML file"""
        try:
            import yaml
            with open(file_path, 'w') as file:
                yaml.dump(config, file, default_flow_style=False, indent=2)
            return True
        except Exception as e:
            logger.error(f"Error saving YAML config: {e}")
            return False
    
    @staticmethod
    def merge_configs(base_config: Dict, override_config: Dict) -> Dict:
        """Merge two configuration dictionaries"""
        try:
            merged = base_config.copy()
            
            for key, value in override_config.items():
                if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
                    merged[key] = ConfigUtils.merge_configs(merged[key], value)
                else:
                    merged[key] = value
            
            return merged
            
        except Exception as e:
            logger.error(f"Error merging configs: {e}")
            return base_config
