"""
Signal Generation Logic
Handles Fade and Breakout signal generation
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class SignalGenerator:
    """Signal generation for fade and breakout strategies"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.fade_config = config.get('fade', {})
        self.breakout_config = config.get('breakout', {})
        self.enable_breakout = config.get('enable_breakout', False)
        
    def generate_fade_signal(self, df: pd.DataFrame, levels: Dict, 
                           volume_profile: Dict) -> Optional[Dict]:
        """Generate fade signal at support/resistance levels"""
        try:
            if len(df) < 10:
                return None
            
            current_bar = df.iloc[-1]
            current_price = current_bar['close']
            
            # Check for level confluence
            if not self._check_level_confluence(current_price, levels):
                return None
            
            # Check for rejection patterns
            rejection_signals = self._check_rejection_patterns(df)
            if not rejection_signals:
                return None
            
            # Check volume confirmation
            if self.fade_config.get('volume_confirmation', True):
                if not self._check_volume_confirmation(df, volume_profile):
                    return None
            
            # Generate signal
            signal = {
                'type': 'fade',
                'direction': self._determine_fade_direction(current_price, levels),
                'entry_price': current_price,
                'confidence': self._calculate_signal_confidence(rejection_signals, levels),
                'levels': self._get_relevant_levels(current_price, levels),
                'rejection_patterns': rejection_signals,
                'timestamp': df.index[-1]
            }
            
            return signal
            
        except Exception as e:
            logger.error(f"Error generating fade signal: {e}")
            return None
    
    def generate_breakout_signal(self, df: pd.DataFrame, levels: Dict, 
                               volume_profile: Dict) -> Optional[Dict]:
        """Generate breakout signal"""
        try:
            if not self.enable_breakout or len(df) < 10:
                return None
            
            current_bar = df.iloc[-1]
            current_price = current_bar['close']
            
            # Check for breakout
            breakout_info = self._check_breakout(df, levels)
            if not breakout_info:
                return None
            
            # Check volume spike
            if not self._check_volume_spike(df, volume_profile):
                return None
            
            # Check breakout confirmation
            if not self._check_breakout_confirmation(df, breakout_info):
                return None
            
            # Generate signal
            signal = {
                'type': 'breakout',
                'direction': breakout_info['direction'],
                'entry_price': current_price,
                'confidence': self._calculate_breakout_confidence(breakout_info, df),
                'broken_level': breakout_info['level'],
                'breakout_strength': breakout_info['strength'],
                'timestamp': df.index[-1]
            }
            
            return signal
            
        except Exception as e:
            logger.error(f"Error generating breakout signal: {e}")
            return None
    
    def _check_level_confluence(self, current_price: float, levels: Dict) -> bool:
        """Check if current price is at a level with sufficient confluence"""
        try:
            confluence_zones = levels.get('confluence_zones', [])
            
            for zone in confluence_zones:
                if (zone['min_price'] <= current_price <= zone['max_price'] and
                    zone['confluence_count'] >= self.fade_config.get('min_touches', 2)):
                    return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking level confluence: {e}")
            return False
    
    def _check_rejection_patterns(self, df: pd.DataFrame) -> List[Dict]:
        """Check for rejection patterns in recent bars"""
        try:
            rejection_patterns = []
            lookback = self.fade_config.get('rejection_candles', 2)
            
            if len(df) < lookback + 1:
                return rejection_patterns
            
            recent_bars = df.tail(lookback + 1)
            
            for i in range(len(recent_bars) - 1):
                bar = recent_bars.iloc[i]
                
                # Check for hammer/doji patterns
                if self._is_hammer_pattern(bar):
                    rejection_patterns.append({
                        'type': 'hammer',
                        'strength': self._calculate_hammer_strength(bar),
                        'timestamp': recent_bars.index[i]
                    })
                
                # Check for shooting star
                if self._is_shooting_star_pattern(bar):
                    rejection_patterns.append({
                        'type': 'shooting_star',
                        'strength': self._calculate_shooting_star_strength(bar),
                        'timestamp': recent_bars.index[i]
                    })
                
                # Check for doji
                if self._is_doji_pattern(bar):
                    rejection_patterns.append({
                        'type': 'doji',
                        'strength': 1,
                        'timestamp': recent_bars.index[i]
                    })
            
            return rejection_patterns
            
        except Exception as e:
            logger.error(f"Error checking rejection patterns: {e}")
            return []
    
    def _is_hammer_pattern(self, bar: pd.Series) -> bool:
        """Check if bar is a hammer pattern"""
        try:
            body_size = abs(bar['close'] - bar['open'])
            lower_wick = min(bar['open'], bar['close']) - bar['low']
            upper_wick = bar['high'] - max(bar['open'], bar['close'])
            total_range = bar['high'] - bar['low']
            
            if total_range == 0:
                return False
            
            # Hammer criteria: long lower wick, small body, small upper wick
            return (lower_wick >= 2 * body_size and 
                    upper_wick <= body_size and
                    lower_wick >= 0.6 * total_range)
            
        except Exception as e:
            logger.error(f"Error checking hammer pattern: {e}")
            return False
    
    def _is_shooting_star_pattern(self, bar: pd.Series) -> bool:
        """Check if bar is a shooting star pattern"""
        try:
            body_size = abs(bar['close'] - bar['open'])
            lower_wick = min(bar['open'], bar['close']) - bar['low']
            upper_wick = bar['high'] - max(bar['open'], bar['close'])
            total_range = bar['high'] - bar['low']
            
            if total_range == 0:
                return False
            
            # Shooting star criteria: long upper wick, small body, small lower wick
            return (upper_wick >= 2 * body_size and 
                    lower_wick <= body_size and
                    upper_wick >= 0.6 * total_range)
            
        except Exception as e:
            logger.error(f"Error checking shooting star pattern: {e}")
            return False
    
    def _is_doji_pattern(self, bar: pd.Series) -> bool:
        """Check if bar is a doji pattern"""
        try:
            body_size = abs(bar['close'] - bar['open'])
            total_range = bar['high'] - bar['low']
            
            if total_range == 0:
                return False
            
            # Doji criteria: very small body relative to range
            return body_size <= 0.1 * total_range
            
        except Exception as e:
            logger.error(f"Error checking doji pattern: {e}")
            return False
    
    def _calculate_hammer_strength(self, bar: pd.Series) -> float:
        """Calculate hammer pattern strength"""
        try:
            body_size = abs(bar['close'] - bar['open'])
            lower_wick = min(bar['open'], bar['close']) - bar['low']
            total_range = bar['high'] - bar['low']
            
            if total_range == 0:
                return 0
            
            # Strength based on wick to body ratio and wick to range ratio
            wick_body_ratio = lower_wick / body_size if body_size > 0 else float('inf')
            wick_range_ratio = lower_wick / total_range
            
            return min(wick_body_ratio * wick_range_ratio, 5.0)  # Cap at 5
            
        except Exception as e:
            logger.error(f"Error calculating hammer strength: {e}")
            return 0
    
    def _calculate_shooting_star_strength(self, bar: pd.Series) -> float:
        """Calculate shooting star pattern strength"""
        try:
            body_size = abs(bar['close'] - bar['open'])
            upper_wick = bar['high'] - max(bar['open'], bar['close'])
            total_range = bar['high'] - bar['low']
            
            if total_range == 0:
                return 0
            
            # Strength based on wick to body ratio and wick to range ratio
            wick_body_ratio = upper_wick / body_size if body_size > 0 else float('inf')
            wick_range_ratio = upper_wick / total_range
            
            return min(wick_body_ratio * wick_range_ratio, 5.0)  # Cap at 5
            
        except Exception as e:
            logger.error(f"Error calculating shooting star strength: {e}")
            return 0
    
    def _check_volume_confirmation(self, df: pd.DataFrame, volume_profile: Dict) -> bool:
        """Check for volume confirmation"""
        try:
            if not volume_profile or 'metrics' not in volume_profile:
                return True  # Skip if no volume profile data
            
            current_bar = df.iloc[-1]
            current_volume = current_bar.get('tick_volume', 1)
            
            # Get average volume
            avg_volume = df['tick_volume'].tail(20).mean() if 'tick_volume' in df.columns else 1
            
            # Check if current volume is above average
            return current_volume >= avg_volume * 1.2  # 20% above average
            
        except Exception as e:
            logger.error(f"Error checking volume confirmation: {e}")
            return True
    
    def _determine_fade_direction(self, current_price: float, levels: Dict) -> str:
        """Determine fade direction based on level type"""
        try:
            confluence_zones = levels.get('confluence_zones', [])
            
            for zone in confluence_zones:
                if zone['min_price'] <= current_price <= zone['max_price']:
                    # Check if it's more of a resistance or support
                    resistance_types = ['swing_highs', 'pdh', 'weekly_high']
                    support_types = ['swing_lows', 'pdl', 'weekly_low']
                    
                    resistance_count = sum(1 for t in zone['types'] if t in resistance_types)
                    support_count = sum(1 for t in zone['types'] if t in support_types)
                    
                    if resistance_count > support_count:
                        return 'sell'
                    elif support_count > resistance_count:
                        return 'buy'
            
            return 'neutral'
            
        except Exception as e:
            logger.error(f"Error determining fade direction: {e}")
            return 'neutral'
    
    def _calculate_signal_confidence(self, rejection_patterns: List[Dict], levels: Dict) -> float:
        """Calculate signal confidence score"""
        try:
            confidence = 0.0
            
            # Base confidence from rejection patterns
            for pattern in rejection_patterns:
                confidence += pattern.get('strength', 1) * 0.2
            
            # Add confidence from level strength
            confluence_zones = levels.get('confluence_zones', [])
            if confluence_zones:
                max_zone_strength = max(zone.get('total_strength', 1) for zone in confluence_zones)
                confidence += min(max_zone_strength * 0.1, 0.5)
            
            return min(confidence, 1.0)  # Cap at 1.0
            
        except Exception as e:
            logger.error(f"Error calculating signal confidence: {e}")
            return 0.0
    
    def _get_relevant_levels(self, current_price: float, levels: Dict) -> List[Dict]:
        """Get levels relevant to current price"""
        try:
            relevant_levels = []
            confluence_zones = levels.get('confluence_zones', [])
            
            for zone in confluence_zones:
                if zone['min_price'] <= current_price <= zone['max_price']:
                    relevant_levels.append(zone)
            
            return relevant_levels
            
        except Exception as e:
            logger.error(f"Error getting relevant levels: {e}")
            return []
    
    def _check_breakout(self, df: pd.DataFrame, levels: Dict) -> Optional[Dict]:
        """Check for breakout conditions"""
        try:
            current_bar = df.iloc[-1]
            current_price = current_bar['close']
            
            confluence_zones = levels.get('confluence_zones', [])
            
            for zone in confluence_zones:
                # Check for upward breakout
                if (current_price > zone['max_price'] and 
                    df.iloc[-2]['close'] <= zone['max_price']):
                    return {
                        'direction': 'buy',
                        'level': zone,
                        'strength': zone.get('total_strength', 1),
                        'breakout_price': current_price
                    }
                
                # Check for downward breakout
                if (current_price < zone['min_price'] and 
                    df.iloc[-2]['close'] >= zone['min_price']):
                    return {
                        'direction': 'sell',
                        'level': zone,
                        'strength': zone.get('total_strength', 1),
                        'breakout_price': current_price
                    }
            
            return None
            
        except Exception as e:
            logger.error(f"Error checking breakout: {e}")
            return None
    
    def _check_volume_spike(self, df: pd.DataFrame, volume_profile: Dict) -> bool:
        """Check for volume spike during breakout"""
        try:
            current_volume = df.iloc[-1].get('tick_volume', 1)
            avg_volume = df['tick_volume'].tail(20).mean() if 'tick_volume' in df.columns else 1
            
            min_spike = self.breakout_config.get('min_volume_spike', 1.5)
            return current_volume >= avg_volume * min_spike
            
        except Exception as e:
            logger.error(f"Error checking volume spike: {e}")
            return True
    
    def _check_breakout_confirmation(self, df: pd.DataFrame, breakout_info: Dict) -> bool:
        """Check for breakout confirmation"""
        try:
            confirmation_bars = self.breakout_config.get('breakout_confirmation', 2)
            
            if len(df) < confirmation_bars + 1:
                return False
            
            direction = breakout_info['direction']
            breakout_price = breakout_info['breakout_price']
            
            # Check if price has stayed above/below breakout level
            recent_bars = df.tail(confirmation_bars)
            
            if direction == 'buy':
                return all(bar['close'] > breakout_price for _, bar in recent_bars.iterrows())
            else:  # sell
                return all(bar['close'] < breakout_price for _, bar in recent_bars.iterrows())
            
        except Exception as e:
            logger.error(f"Error checking breakout confirmation: {e}")
            return False
    
    def _calculate_breakout_confidence(self, breakout_info: Dict, df: pd.DataFrame) -> float:
        """Calculate breakout signal confidence"""
        try:
            confidence = 0.0
            
            # Base confidence from level strength
            confidence += min(breakout_info.get('strength', 1) * 0.2, 0.6)
            
            # Add confidence from volume
            current_volume = df.iloc[-1].get('tick_volume', 1)
            avg_volume = df['tick_volume'].tail(20).mean() if 'tick_volume' in df.columns else 1
            
            if current_volume > avg_volume * 2:
                confidence += 0.3
            elif current_volume > avg_volume * 1.5:
                confidence += 0.2
            
            return min(confidence, 1.0)
            
        except Exception as e:
            logger.error(f"Error calculating breakout confidence: {e}")
            return 0.0
