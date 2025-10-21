"""
Data Manager for Backtesting
Handles historical data loading and preparation
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import logging
import os
import MetaTrader5 as mt5
import pytz

logger = logging.getLogger(__name__)


class DataManager:
    """Manages historical data for backtesting"""
    
    def __init__(self, symbol: str = "XAUUSDm", timezone: str = "Asia/Ho_Chi_Minh"):
        self.symbol = symbol
        self.timezone = pytz.timezone(timezone)
        self.data_cache = {}
        
    def load_historical_data(self, start_date: datetime, end_date: datetime, 
                           timeframe: str = "M5", bars: int = 10000) -> pd.DataFrame:
        """Load historical data from MT5"""
        try:
            logger.info(f"Loading historical data for {self.symbol} from {start_date} to {end_date}")
            
            # Initialize MT5 if not already done
            if not mt5.initialize():
                logger.error("Failed to initialize MT5")
                return pd.DataFrame()
            
            # Convert timeframe string to MT5 constant
            tf_map = {
                'M1': mt5.TIMEFRAME_M1,
                'M5': mt5.TIMEFRAME_M5,
                'M15': mt5.TIMEFRAME_M15,
                'M30': mt5.TIMEFRAME_M30,
                'H1': mt5.TIMEFRAME_H1,
                'H4': mt5.TIMEFRAME_H4,
                'D1': mt5.TIMEFRAME_D1
            }
            
            mt5_timeframe = tf_map.get(timeframe, mt5.TIMEFRAME_M5)
            
            # Get historical data
            rates = mt5.copy_rates_range(self.symbol, mt5_timeframe, start_date, end_date)
            
            if rates is None or len(rates) == 0:
                logger.error(f"No data received for {self.symbol}")
                return pd.DataFrame()
            
            # Convert to DataFrame
            df = pd.DataFrame(rates)
            df['time'] = pd.to_datetime(df['time'], unit='s')
            df.set_index('time', inplace=True)
            
            # Add tick_volume if not present (for volume profile)
            if 'tick_volume' not in df.columns:
                df['tick_volume'] = df['real_volume'] if 'real_volume' in df.columns else df['volume']
            
            # Ensure timezone
            df.index = df.index.tz_localize('UTC').tz_convert(self.timezone)
            
            logger.info(f"Loaded {len(df)} bars of {timeframe} data")
            return df
            
        except Exception as e:
            logger.error(f"Error loading historical data: {e}")
            return pd.DataFrame()
    
    def load_multiple_timeframes(self, start_date: datetime, end_date: datetime,
                                timeframes: List[str] = None) -> Dict[str, pd.DataFrame]:
        """Load data for multiple timeframes"""
        try:
            if timeframes is None:
                timeframes = ['M5', 'M15', 'H1', 'H4', 'D1']
            
            data = {}
            
            for tf in timeframes:
                logger.info(f"Loading {tf} data...")
                df = self.load_historical_data(start_date, end_date, tf)
                if not df.empty:
                    data[tf] = df
                else:
                    logger.warning(f"No data loaded for {tf}")
            
            return data
            
        except Exception as e:
            logger.error(f"Error loading multiple timeframes: {e}")
            return {}
    
    def save_data_to_csv(self, data: pd.DataFrame, filename: str):
        """Save data to CSV file"""
        try:
            os.makedirs('data/historical', exist_ok=True)
            filepath = f'data/historical/{filename}'
            data.to_csv(filepath)
            logger.info(f"Data saved to {filepath}")
            
        except Exception as e:
            logger.error(f"Error saving data to CSV: {e}")
    
    def load_data_from_csv(self, filename: str) -> pd.DataFrame:
        """Load data from CSV file"""
        try:
            filepath = f'data/historical/{filename}'
            if not os.path.exists(filepath):
                logger.error(f"File not found: {filepath}")
                return pd.DataFrame()
            
            df = pd.read_csv(filepath, index_col=0, parse_dates=True)
            df.index = df.index.tz_localize('UTC').tz_convert(self.timezone)
            
            logger.info(f"Data loaded from {filepath}: {len(df)} bars")
            return df
            
        except Exception as e:
            logger.error(f"Error loading data from CSV: {e}")
            return pd.DataFrame()
    
    def prepare_backtest_data(self, data: pd.DataFrame, 
                             resample_to: str = None) -> pd.DataFrame:
        """Prepare data for backtesting"""
        try:
            # Ensure we have required columns
            required_columns = ['open', 'high', 'low', 'close', 'tick_volume']
            missing_columns = [col for col in required_columns if col not in data.columns]
            
            if missing_columns:
                logger.warning(f"Missing columns: {missing_columns}")
                # Add dummy columns if missing
                for col in missing_columns:
                    if col == 'tick_volume':
                        data[col] = data['volume'] if 'volume' in data.columns else 1000
                    else:
                        data[col] = data['close']  # Use close as fallback
            
            # Resample if requested
            if resample_to:
                data = self._resample_data(data, resample_to)
            
            # Remove any NaN values
            data = data.dropna()
            
            # Sort by time
            data = data.sort_index()
            
            logger.info(f"Prepared backtest data: {len(data)} bars")
            return data
            
        except Exception as e:
            logger.error(f"Error preparing backtest data: {e}")
            return pd.DataFrame()
    
    def _resample_data(self, data: pd.DataFrame, timeframe: str) -> pd.DataFrame:
        """Resample data to different timeframe"""
        try:
            # Map timeframe to pandas resample string
            tf_map = {
                'M1': '1T',
                'M5': '5T',
                'M15': '15T',
                'M30': '30T',
                'H1': '1H',
                'H4': '4H',
                'D1': '1D'
            }
            
            pandas_tf = tf_map.get(timeframe, '5T')
            
            # Resample OHLCV data
            resampled = data.resample(pandas_tf).agg({
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'tick_volume': 'sum'
            })
            
            # Remove any NaN values
            resampled = resampled.dropna()
            
            logger.info(f"Resampled data to {timeframe}: {len(resampled)} bars")
            return resampled
            
        except Exception as e:
            logger.error(f"Error resampling data: {e}")
            return data
    
    def get_data_summary(self, data: pd.DataFrame) -> Dict:
        """Get summary statistics of data"""
        try:
            if data.empty:
                return {}
            
            summary = {
                'symbol': self.symbol,
                'start_date': data.index.min(),
                'end_date': data.index.max(),
                'total_bars': len(data),
                'timeframe': 'Unknown',
                'price_range': {
                    'min': data['low'].min(),
                    'max': data['high'].max()
                },
                'volume_stats': {
                    'avg_volume': data['tick_volume'].mean(),
                    'max_volume': data['tick_volume'].max(),
                    'min_volume': data['tick_volume'].min()
                },
                'price_stats': {
                    'avg_close': data['close'].mean(),
                    'volatility': data['close'].pct_change().std() * 100
                }
            }
            
            return summary
            
        except Exception as e:
            logger.error(f"Error getting data summary: {e}")
            return {}
    
    def validate_data_quality(self, data: pd.DataFrame) -> Dict:
        """Validate data quality for backtesting"""
        try:
            issues = []
            warnings = []
            
            # Check for missing data
            missing_data = data.isnull().sum()
            if missing_data.any():
                issues.append(f"Missing data in columns: {missing_data[missing_data > 0].to_dict()}")
            
            # Check for duplicate timestamps
            if data.index.duplicated().any():
                issues.append("Duplicate timestamps found")
            
            # Check for gaps in data
            time_diffs = data.index.to_series().diff()
            expected_diff = pd.Timedelta(minutes=5)  # Assuming M5 data
            large_gaps = time_diffs > expected_diff * 2
            if large_gaps.any():
                warnings.append(f"Large time gaps found: {large_gaps.sum()} gaps")
            
            # Check for price anomalies
            price_changes = data['close'].pct_change().abs()
            large_changes = price_changes > 0.1  # 10% change
            if large_changes.any():
                warnings.append(f"Large price changes found: {large_changes.sum()} instances")
            
            # Check for zero or negative prices
            invalid_prices = (data[['open', 'high', 'low', 'close']] <= 0).any().any()
            if invalid_prices:
                issues.append("Invalid prices (zero or negative) found")
            
            return {
                'is_valid': len(issues) == 0,
                'issues': issues,
                'warnings': warnings,
                'data_quality_score': max(0, 100 - len(issues) * 20 - len(warnings) * 5)
            }
            
        except Exception as e:
            logger.error(f"Error validating data quality: {e}")
            return {
                'is_valid': False,
                'issues': [f"Validation error: {str(e)}"],
                'warnings': [],
                'data_quality_score': 0
            }
