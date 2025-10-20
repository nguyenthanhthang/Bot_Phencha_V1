import numpy as np
import pandas as pd
from ta.trend import ADXIndicator

def ma_slope(series, length):
    s = series.rolling(length).mean()
    return (s - s.shift(1))

def build_orb_signal(df, cfg):
    # df: ohlc M15
    atr = (df["high"]-df["low"]).rolling(cfg["atr_period"]).mean()  # ATR đơn giản cho nhanh
    adx = ADXIndicator(df["high"], df["low"], df["close"], window=14).adx()

    # xác định range tiền London theo giờ local
    mask = (df["time"].dt.strftime("%H:%M")>=cfg["range_local"][0]) & (df["time"].dt.strftime("%H:%M")<=cfg["range_local"][1])
    pre = df.loc[mask]
    if pre.empty: return None

    hi, lo = pre["high"].max(), pre["low"].min()
    buf = cfg["buffer_atr_mult"] * atr.iloc[-1]
    entry_buy  = hi + buf
    entry_sell = lo - buf

    # filter ADX & MA slope
    slope = ma_slope(df["close"], cfg["ma_slope_len"]).iloc[-1]
    if adx.iloc[-1] < cfg["adx_min"]: return None

    return {
        "entry_buy": entry_buy,
        "entry_sell": entry_sell,
        "atr": atr.iloc[-1]
    }
