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

def build_volume_profile_scaling_signal(df, cfg):
    """
    Xây dựng tín hiệu Volume Profile với tính năng SCALING IN
    - Lệnh 1: 0.05 lot ngay lập tức
    - Lệnh 2: 0.05 lot thêm vào (nếu có cơ hội)
    - Cùng SL 3 giá (30 pip)
    
    Args:
        df: DataFrame OHLC với cột time, open, high, low, close, tick_volume
        cfg: Config dictionary chứa các tham số strategy
    
    Returns:
        dict: Signal dictionary với scaling plan hoặc None nếu không có tín hiệu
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
    
    # SL cố định 3 giá (30 pip) thay vì tính theo HVN
    sl_distance = 0.003  # 30 pip = 3 giá
    
    # Tín hiệu bounce tại HVN
    for hvn in hvn_levels:
        if current_bar['low'] <= hvn <= current_bar['high']:
            if trend_bias == "long" and current_price > hvn:
                # Xu hướng tăng: bounce từ hỗ trợ HVN
                signal = "long"
                signal_type = "bounce"
                entry_price = current_price
                stop_loss = entry_price - sl_distance  # SL cố định 30 pip
                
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
                stop_loss = entry_price + sl_distance  # SL cố định 30 pip
                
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
                    stop_loss = entry_price - sl_distance  # SL cố định 30 pip
                    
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
                    stop_loss = entry_price + sl_distance  # SL cố định 30 pip
                    
                    alt_target = None
                    if len(hvn_levels) > 1:
                        lower_hvn = min(hvn_levels)
                        if lower_hvn < hvn:
                            alt_target = lower_hvn
                    
                    take_profit = compute_take_profit(entry_price, stop_loss, "short", alt_target)
                    break
    
    if signal is None:
        return None
    
    # Tính toán scaling plan
    lot_size = 0.05  # Cố định 0.05 lot mỗi lệnh
    max_entries = 2  # Tối đa 2 lệnh
    
    # Tính scaling levels
    scaling_plan = []
    
    if signal == "long":
        # Lệnh 1: Market order ngay lập tức
        scaling_plan.append({
            "entry_type": "market",
            "volume": lot_size,
            "price": entry_price,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "order_id": 1
        })
        
        # Lệnh 2: Limit order thấp hơn (trong vùng hỗ trợ)
        # Đặt limit order cách entry 10-15 pip
        limit_distance = 0.0015  # 15 pip
        limit_price = entry_price - limit_distance
        
        # Đảm bảo limit price không quá gần SL
        if limit_price > stop_loss + 0.0005:  # Cách SL ít nhất 5 pip
            scaling_plan.append({
                "entry_type": "limit",
                "volume": lot_size,
                "price": limit_price,
                "stop_loss": stop_loss,
                "take_profit": take_profit,
                "order_id": 2
            })
    
    else:  # signal == "short"
        # Lệnh 1: Market order ngay lập tức
        scaling_plan.append({
            "entry_type": "market",
            "volume": lot_size,
            "price": entry_price,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "order_id": 1
        })
        
        # Lệnh 2: Limit order cao hơn (trong vùng kháng cự)
        # Đặt limit order cách entry 10-15 pip
        limit_distance = 0.0015  # 15 pip
        limit_price = entry_price + limit_distance
        
        # Đảm bảo limit price không quá gần SL
        if limit_price < stop_loss - 0.0005:  # Cách SL ít nhất 5 pip
            scaling_plan.append({
                "entry_type": "limit",
                "volume": lot_size,
                "price": limit_price,
                "stop_loss": stop_loss,
                "take_profit": take_profit,
                "order_id": 2
            })
    
    # Tính total risk
    total_volume = sum(entry["volume"] for entry in scaling_plan)
    total_risk = total_volume * sl_distance * 100000  # Risk tính theo USD
    
    return {
        "signal": signal,
        "signal_type": signal_type,
        "entry_price": entry_price,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "sl_distance": sl_distance,
        "scaling_plan": scaling_plan,
        "total_volume": total_volume,
        "total_risk": total_risk,
        "hvn_levels": hvn_levels,
        "lvn_level": lvn_level,
        "ema_200": ema_200,
        "trend_bias": trend_bias,
        "profile_lookback": profile_lookback,
        "bin_size": bin_size,
        "lot_size": lot_size,
        "max_entries": max_entries
    }
