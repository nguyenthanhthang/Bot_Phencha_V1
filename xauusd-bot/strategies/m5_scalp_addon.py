# strategies/m5_scalp_addon.py
from dataclasses import dataclass
import numpy as np
import pandas as pd

@dataclass
class M5ScalpParams:
    micro_break_peak: float = 0.03   # peak hours
    micro_break_off: float  = 0.05   # other hours
    tp_atr: float = 0.6
    sl_atr: float = 0.4
    trail_k: float = 0.2
    session_start: int = 7
    session_end: int = 22

class M5ScalpAddon:
    """
    Input df_dict:
      "M5":  DataFrame M5
      "M15": DataFrame M15 (để suy ra mtf_trend)
    Output:
      trades_df, signals_df
    """
    def __init__(self, params: M5ScalpParams = M5ScalpParams()):
        self.p = params

    @staticmethod
    def _ema(x, n): return x.ewm(span=n, adjust=False).mean()
    @staticmethod
    def _atr(df, n=14):
        tr = pd.concat([
            df["high"]-df["low"],
            (df["high"]-df["close"].shift()).abs(),
            (df["low"]-df["close"].shift()).abs()
        ], axis=1).max(axis=1)
        return tr.rolling(n).mean()
    @staticmethod
    def _rsi(close, n=14):
        d = close.diff()
        up = d.clip(lower=0); down = -d.clip(upper=0)
        ru = up.ewm(alpha=1/n, adjust=False).mean()
        rd = down.ewm(alpha=1/n, adjust=False).mean().replace(0,np.nan)
        rs = ru/rd; return 100 - 100/(1+rs)

    def _add_ind(self, df):
        df = df.copy()
        df["ema20"] = self._ema(df["close"], 20)
        df["atr14"] = self._atr(df, 14)
        df["rsi14"] = self._rsi(df["close"], 14)
        if "volume" in df.columns: df["vol_sma20"]=df["volume"].rolling(20).mean()
        return df

    def backtest(self, df_dict: dict, export_signals: bool = True):
        m5  = self._add_ind(df_dict["M5"])
        m15 = self._add_ind(df_dict["M15"])

        # trend align từ M15 xuống M5
        mtf_trend = ((m15["ema20"]>self._ema(m15["close"],50)).astype(int)).reindex(m5.index, method="ffill").fillna(0)
        m5["hour"] = m5.index.hour
        micro = np.where((m5["hour"]>=self.p.session_start)&(m5["hour"]<=self.p.session_end),
                         self.p.micro_break_peak, self.p.micro_break_off)

        pullback_ok = (m5["low"] <= m5["ema20"]) & (m5["close"] > m5["ema20"])
        rsi_ok = m5["rsi14"] > 50
        micro_break = m5["close"] > (m5["ema20"] + micro*m5["atr14"])
        vol_ok = True
        if "vol_sma20" in m5.columns: vol_ok = m5["volume"] > m5["vol_sma20"]
        long_sig = (mtf_trend>0) & pullback_ok & rsi_ok & micro_break & vol_ok

        trades=[]; signals=[]
        in_pos=False; entry=0; tp=0; sl=0; entry_t=None

        for t,r in m5.iterrows():
            if not in_pos:
                if long_sig.loc[t]:
                    in_pos=True; entry=r["close"]; entry_t=t
                    tp = entry + self.p.tp_atr*r["atr14"]
                    sl = entry - self.p.sl_atr*r["atr14"]
                    if export_signals:
                        signals.append({"time":t,"side":"BUY","size":1.0,"tp":tp,"sl":sl,"comment":"M5-entry"})
            else:
                sl = max(sl, r["ema20"] - self.p.trail_k*r["atr14"])
                hit_tp = r["high"] >= tp
                hit_sl = r["low"]  <= sl
                if hit_tp or hit_sl:
                    exit_px = tp if hit_tp else sl
                    ret = (exit_px/entry - 1.0)*100.0
                    trades.append({"Entry":entry_t,"Exit":t,"Side":"Long","Entry":entry,"ExitPrice":exit_px,"Return %":ret})
                    in_pos=False

        if in_pos:
            r = m5.iloc[-1]
            exit_px = r["close"]
            ret = (exit_px/entry-1.0)*100.0
            trades.append({"Entry":entry_t,"Exit":m5.index[-1],"Side":"Long","Entry":entry,"ExitPrice":exit_px,"Return %":ret})
        return pd.DataFrame(trades), pd.DataFrame(signals)
