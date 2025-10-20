import pandas as pd
import numpy as np
from datetime import datetime
import pytz

def format_time(timestamp):
    """Format timestamp for logging"""
    return timestamp.strftime("%Y-%m-%d %H:%M:%S")

def safe_divide(a, b, default=0):
    """Safe division with default value"""
    return a / b if b != 0 else default

def round_to_tick_size(price, tick_size):
    """Round price to symbol's tick size"""
    return round(price / tick_size) * tick_size

def get_current_equity(mt5_connection):
    """Get current account equity"""
    account_info = mt5_connection.account_info()
    return account_info.equity if account_info else 10000  # fallback
