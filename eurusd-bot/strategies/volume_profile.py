import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from collections import deque
from math import floor, ceil

def calculate_ema(series, period):
    """Tính EMA với period cho trước"""
    if len(series) < period:
        return None
    alpha = 2 / (period + 1)
    ema = series.iloc[:period].mean()  # Khởi tạo EMA = SMA
    for i in range(period, len(series)):
        ema = alpha * series.iloc[i] + (1 - alpha) * ema
    return ema

def build_volume_profile_histogram(recent_data, bin_size):
    """
    Xây dựng histogram volume profile từ dữ liệu gần đây
    Tương tự như logic trong class Strategy của bạn
    """
    prices = [p for (p, v) in recent_data]
    volumes = [v for (p, v) in recent_data]
    
    if not prices or not volumes:
        return [], []
    
    min_price = floor(min(prices) / bin_size) * bin_size
    max_price = ceil(max(prices) / bin_size) * bin_size
    num_bins = int(round((max_price - min_price) / bin_size)) + 1
    
    profile = [0.0] * num_bins
    for (price, vol) in recent_data:
        idx = int(round((price - min_price) / bin_size))
        if 0 <= idx < num_bins:
            profile[idx] += vol
    
    return profile, min_price

def find_hvn_levels(profile, min_price, bin_size, max_levels=2):
    """
    Tìm các mức HVN (High Volume Node) từ histogram
    """
    hvn_indices = sorted(range(len(profile)), key=lambda i: profile[i], reverse=True)
    hvn_indices = [i for i in hvn_indices if profile[i] > 0]
    
    hvn_levels = []
    used = [False] * len(profile)
    
    for idx in hvn_indices:
        if len(hvn_levels) >= max_levels:
            break
        if used[idx]:
            continue
        
        # Mark nearby bins as used (within ±2 bins)
        for j in range(max(0, idx-2), min(len(profile)-1, idx+2)+1):
            used[j] = True
        
        price_level = min_price + idx * bin_size
        hvn_levels.append(price_level)
    
    return hvn_levels

def find_lvn_level(profile, min_price, bin_size, hvn_levels):
    """
    Tìm mức LVN (Low Volume Node) giữa 2 HVN
    """
    if len(hvn_levels) < 2:
        return None
    
    hvn_levels.sort()
    low_idx = int(round((hvn_levels[0] - min_price) / bin_size))
    high_idx = int(round((hvn_levels[1] - min_price) / bin_size))
    
    if low_idx < high_idx:
        mid_idx = min(range(low_idx, high_idx+1), key=lambda i: profile[i])
        return min_price + mid_idx * bin_size
    
    return None

def compute_take_profit(entry, sl, direction, alt_target=None, min_rr=1.5):
    """
    Tính take profit đảm bảo R:R >= min_rr
    """
    risk = abs(entry - sl)
    
    if alt_target:
        tp = alt_target
        if direction == "long":
            if tp - entry < min_rr * risk:
                tp = entry + min_rr * risk
        else:
            if entry - tp < min_rr * risk:
                tp = entry - min_rr * risk
        return tp
    else:
        return entry + (min_rr * risk if direction == "long" else -min_rr * risk)

def build_volume_profile_signal(df, cfg):
    """
    Xây dựng tín hiệu Volume Profile cho EURUSD
    Implement theo logic của class Strategy bạn cung cấp
    
    Args:
        df: DataFrame OHLC với cột time, open, high, low, close, tick_volume
        cfg: Config dictionary chứa các tham số strategy
    
    Returns:
        dict: Signal dictionary hoặc None nếu không có tín hiệu
    """
    profile_lookback = cfg.get("profile_lookback", 100)
    if len(df) < profile_lookback:
        return None
    
    # Lấy dữ liệu gần đây để tính volume profile
    recent_data = df.tail(profile_lookback).copy()
    
    # Tính EMA200 để xác định xu hướng
    ema_period = cfg.get("ema_period", 200)
    if len(df) < ema_period:
        return None
    
    ema_200 = calculate_ema(df["close"], ema_period)
    if ema_200 is None:
        return None
    
    current_bar = df.iloc[-1]
    current_price = current_bar['close']
    
    # Xác định xu hướng
    if current_price > ema_200:
        trend_bias = "long"
    elif current_price < ema_200:
        trend_bias = "short"
    else:
        return None  # Không xác định được xu hướng
    
    # Xây dựng histogram volume profile
    bin_size = cfg.get("bin_size", 0.0005)  # 5 pip
    recent_data_list = []
    for _, row in recent_data.iterrows():
        median_price = (row['high'] + row['low']) / 2.0
        tick_volume = row['tick_volume']
        recent_data_list.append((median_price, tick_volume))
    
    profile, min_price = build_volume_profile_histogram(recent_data_list, bin_size)
    if not profile:
        return None
    
    # Tìm HVN levels
    hvn_levels = find_hvn_levels(profile, min_price, bin_size, max_levels=2)
    if len(hvn_levels) < 2:
        return None
    
    # Tìm LVN level
    lvn_level = find_lvn_level(profile, min_price, bin_size, hvn_levels)
    
    # Kiểm tra tín hiệu bounce tại HVN
    signal = None
    signal_type = None
    entry_price = None
    stop_loss = None
    take_profit = None
    
    sl_distance = cfg.get("sl_distance", 0.0008)  # 8 pip default
    
    # Tín hiệu bounce tại HVN
    for hvn in hvn_levels:
        if current_bar['low'] <= hvn <= current_bar['high']:
            if trend_bias == "long" and current_price > hvn:
                # Xu hướng tăng: bounce từ hỗ trợ HVN
                signal = "long"
                signal_type = "bounce"
                entry_price = current_price
                stop_loss = hvn - sl_distance
                
                # Tính TP với target là HVN cao hơn
                alt_target = None
                if len(hvn_levels) > 1:
                    higher_hvn = max(hvn_levels)
                    if higher_hvn > hvn:
                        alt_target = higher_hvn
                
                take_profit = compute_take_profit(entry_price, stop_loss, "long", alt_target)
                break
                
            elif trend_bias == "short" and current_price < hvn:
                # Xu hướng giảm: bounce từ kháng cự HVN
                signal = "short"
                signal_type = "bounce"
                entry_price = current_price
                stop_loss = hvn + sl_distance
                
                # Tính TP với target là HVN thấp hơn
                alt_target = None
                if len(hvn_levels) > 1:
                    lower_hvn = min(hvn_levels)
                    if lower_hvn < hvn:
                        alt_target = lower_hvn
                
                take_profit = compute_take_profit(entry_price, stop_loss, "short", alt_target)
                break
    
    # Tín hiệu breakout nếu không có bounce
    if signal is None:
        volumes = [v for (p, v) in recent_data_list]
        avg_vol = sum(volumes[-10:]) / 10 if len(volumes) >= 10 else sum(volumes) / len(volumes)
        current_volume = current_bar['tick_volume']
        
        if current_volume > 1.2 * avg_vol:  # Volume breakout threshold
            for hvn in hvn_levels:
                if trend_bias == "long" and current_bar['open'] < hvn < current_price:
                    # Breakout lên trên HVN
                    signal = "long"
                    signal_type = "breakout"
                    entry_price = current_price
                    stop_loss = hvn - sl_distance
                    
                    alt_target = None
                    if len(hvn_levels) > 1:
                        higher_hvn = max(hvn_levels)
                        if higher_hvn > hvn:
                            alt_target = higher_hvn
                    
                    take_profit = compute_take_profit(entry_price, stop_loss, "long", alt_target)
                    break
                    
                elif trend_bias == "short" and current_bar['open'] > hvn > current_price:
                    # Breakout xuống dưới HVN
                    signal = "short"
                    signal_type = "breakout"
                    entry_price = current_price
                    stop_loss = hvn + sl_distance
                    
                    alt_target = None
                    if len(hvn_levels) > 1:
                        lower_hvn = min(hvn_levels)
                        if lower_hvn < hvn:
                            alt_target = lower_hvn
                    
                    take_profit = compute_take_profit(entry_price, stop_loss, "short", alt_target)
                    break
    
    if signal is None:
        return None
    
    # Tính toán risk và volume - tương thích với framework
    risk_per_trade = cfg.get("risk_per_trade_pct", 0.01)
    account_balance = cfg.get("account_balance", 10000)
    
    # Tính SL distance
    sl_distance = abs(entry_price - stop_loss)
    if sl_distance <= 0:
        return None
    
    # Tính volume sử dụng framework function (sẽ được tính trong executor)
    # Ở đây chỉ return thông tin cần thiết
    risk_amount = account_balance * risk_per_trade
    
    return {
        "signal": signal,
        "signal_type": signal_type,
        "entry_price": entry_price,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "sl_distance": sl_distance,  # SL distance để tính volume
        "risk_per_trade": risk_per_trade,  # Risk % để tính volume
        "hvn_levels": hvn_levels,
        "lvn_level": lvn_level,
        "ema_200": ema_200,
        "trend_bias": trend_bias,
        "risk_amount": risk_amount,
        "profile_lookback": profile_lookback,
        "bin_size": bin_size
    }
