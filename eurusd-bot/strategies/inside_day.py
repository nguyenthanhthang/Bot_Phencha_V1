import numpy as np
import pandas as pd
from ta.trend import ADXIndicator

def is_nr7(df, period=7):
    """Check if current bar is NR7 (Narrow Range 7)"""
    if len(df) < period:
        return False
    
    recent_ranges = df["high"].tail(period) - df["low"].tail(period)
    current_range = recent_ranges.iloc[-1]
    
    # Current bar has the smallest range in the last 7 bars
    return current_range == recent_ranges.min()

def is_inside_day(df):
    """Check if current bar is inside day"""
    if len(df) < 2:
        return False
    
    current = df.iloc[-1]
    previous = df.iloc[-2]
    
    # Current high < previous high and current low > previous low
    return (current["high"] < previous["high"] and 
            current["low"] > previous["low"])

def build_inside_day_signal(df, cfg):
    """Build inside day/NR7 signal"""
    if len(df) < cfg["nr7_period"] + 1:
        return None
    
    # Check for inside day or NR7
    if not (is_inside_day(df) or is_nr7(df, cfg["nr7_period"])):
        return None
    
    # Calculate ATR for stop loss
    atr = (df["high"] - df["low"]).rolling(cfg["atr_period"]).mean()
    if atr.iloc[-1] is None or np.isnan(atr.iloc[-1]):
        return None
    
    # ADX filter
    adx = ADXIndicator(df["high"], df["low"], df["close"], window=14).adx()
    if adx.iloc[-1] < cfg["adx_min"]:
        return None
    
    current = df.iloc[-1]
    previous = df.iloc[-2]
    
    # Breakout levels
    entry_buy = previous["high"]
    entry_sell = previous["low"]
    
    return {
        "entry_buy": entry_buy,
        "entry_sell": entry_sell,
        "atr": atr.iloc[-1],
        "pattern": "inside_day" if is_inside_day(df) else "nr7"
    }
