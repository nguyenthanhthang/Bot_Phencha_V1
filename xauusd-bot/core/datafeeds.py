import MetaTrader5 as mt5, pandas as pd, pytz
from datetime import datetime, timedelta

TF = {"M1":mt5.TIMEFRAME_M1,"M5":mt5.TIMEFRAME_M5,"M15":mt5.TIMEFRAME_M15,"H1":mt5.TIMEFRAME_H1,"H4":mt5.TIMEFRAME_H4,"D1":mt5.TIMEFRAME_D1}

def init_mt5(path=None):
    kw = {"path": path} if path else {}
    if not mt5.initialize(**kw):
        raise SystemExit(f"MT5 init fail: {mt5.last_error()}")

def ohlc(symbol, tf="M1", bars=50000, tz="Asia/Ho_Chi_Minh"):
    rates = mt5.copy_rates_from_pos(symbol, TF[tf], 0, bars)
    if rates is None: raise SystemExit(f"copy_rates fail: {mt5.last_error()}")
    df = pd.DataFrame(rates); tzinfo = pytz.timezone(tz)
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True).dt.tz_convert(tzinfo)
    return df[["time","open","high","low","close","tick_volume"]]

def m1_last_ndays(symbol, ndays=3, tz="Asia/Ho_Chi_Minh"):
    end = datetime.utcnow(); start = end - timedelta(days=ndays+1)
    rates = mt5.copy_rates_range(symbol, TF["M1"], start, end)
    if rates is None: raise SystemExit(f"copy_range fail: {mt5.last_error()}")
    df = pd.DataFrame(rates); tzinfo = pytz.timezone(tz)
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True).dt.tz_convert(tzinfo)
    return df[["time","open","high","low","close","tick_volume"]]

