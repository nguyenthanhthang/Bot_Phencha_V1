"""
Position Sizing Module
Tính khối lượng theo % rủi ro cho XAUUSD và các symbol khác
"""

import MetaTrader5 as mt5
from typing import Tuple, Optional
import logging

logger = logging.getLogger(__name__)


def calc_volume_by_risk(symbol: str, entry_price: float, sl_price: float, equity: float,
                        risk_pct: float, min_volume_guard: bool = True) -> Tuple[Optional[float], float]:
    """
    Tính khối lượng theo % rủi ro tiền. Dành cho XAUUSD (hoặc mọi symbol MT5 chuẩn).
    
    Args:
        symbol: Symbol name (e.g., 'XAUUSDm')
        entry_price: Entry price
        sl_price: Stop loss price
        equity: Account equity
        risk_pct: Risk percentage (e.g., 5.0 for 5%)
        min_volume_guard: Whether to enforce minimum volume check
        
    Returns:
        Tuple of (volume, risk_money)
        - volume: Calculated volume or None if invalid
        - risk_money: Risk amount in USD
    """
    try:
        # Get symbol info
        si = mt5.symbol_info(symbol)
        if not si:
            logger.error(f"Symbol info not found for {symbol}")
            return None, 0.0

        # Calculate stop distance in price units
        stop_distance_usd = abs(entry_price - sl_price)  # USD/oz for gold
        if stop_distance_usd <= 0:
            logger.error("Invalid stop distance")
            return None, 0.0

        # Calculate pip value per lot
        # For XAUUSD: tick_value is usually $10 per 0.01 move
        pip_value_per_lot = si.trade_tick_value / si.trade_tick_size

        # Calculate risk amount
        risk_money = equity * (risk_pct / 100.0)
        
        # Calculate raw volume
        raw_volume = risk_money / (stop_distance_usd * pip_value_per_lot)

        # Normalize according to volume step
        step = si.volume_step
        vol = round(raw_volume / step) * step
        
        # Apply volume limits
        vol = max(si.volume_min, min(si.volume_max, vol))

        # Guard: if SL is too far and volume < volume_min, don't trade
        if min_volume_guard and vol <= 0:
            logger.warning(f"Volume too small due to large stop distance: {vol}")
            return None, risk_money

        logger.debug(f"Calculated volume: {vol} for {symbol}, risk: ${risk_money:.2f}")
        return vol, risk_money

    except Exception as e:
        logger.error(f"Error calculating volume by risk: {e}")
        return None, 0.0


def calc_volume_by_risk_atr(symbol: str, entry_price: float, atr: float, equity: float,
                           risk_pct: float, atr_multiplier: float = 2.0) -> Tuple[Optional[float], float]:
    """
    Calculate volume using ATR-based stop loss
    
    Args:
        symbol: Symbol name
        entry_price: Entry price
        atr: Average True Range value
        equity: Account equity
        risk_pct: Risk percentage
        atr_multiplier: ATR multiplier for stop distance
        
    Returns:
        Tuple of (volume, risk_money)
    """
    try:
        # Calculate stop distance using ATR
        stop_distance = atr * atr_multiplier
        
        # Use the main function with ATR-based stop
        return calc_volume_by_risk(symbol, entry_price, entry_price - stop_distance, 
                                 equity, risk_pct)
        
    except Exception as e:
        logger.error(f"Error calculating volume by ATR risk: {e}")
        return None, 0.0


def validate_position_size(symbol: str, volume: float) -> bool:
    """
    Validate if position size is within limits
    
    Args:
        symbol: Symbol name
        volume: Volume to validate
        
    Returns:
        True if valid, False otherwise
    """
    try:
        si = mt5.symbol_info(symbol)
        if not si:
            return False
            
        return si.volume_min <= volume <= si.volume_max
        
    except Exception as e:
        logger.error(f"Error validating position size: {e}")
        return False


def get_max_position_size(symbol: str, equity: float, max_risk_pct: float = 10.0) -> float:
    """
    Get maximum position size based on equity and risk limits
    
    Args:
        symbol: Symbol name
        equity: Account equity
        max_risk_pct: Maximum risk percentage
        
    Returns:
        Maximum position size
    """
    try:
        si = mt5.symbol_info(symbol)
        if not si:
            return 0.0
            
        # Calculate maximum risk amount
        max_risk_amount = equity * (max_risk_pct / 100.0)
        
        # Estimate maximum volume based on minimum price movement
        min_price_move = si.trade_tick_size
        pip_value_per_lot = si.trade_tick_value / si.trade_tick_size
        
        # Conservative estimate: assume 1% price movement
        estimated_stop_distance = entry_price * 0.01 if 'entry_price' in locals() else 20.0
        max_volume = max_risk_amount / (estimated_stop_distance * pip_value_per_lot)
        
        # Apply symbol limits
        max_volume = min(max_volume, si.volume_max)
        
        return max_volume
        
    except Exception as e:
        logger.error(f"Error calculating max position size: {e}")
        return 0.0
