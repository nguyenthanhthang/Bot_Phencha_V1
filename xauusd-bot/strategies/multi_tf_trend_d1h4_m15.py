# strategies/multi_tf_trend_d1h4_m15.py
from dataclasses import dataclass
import numpy as np
import pandas as pd

@dataclass
class MultiTFTrendParams:
    d1_ema_spread_min: float = 0.005      # 0.5%
    m15_rsi_long: float = 52.0
    m15_rsi_short: float = 48.0
    m15_break_k: float = 0.10             # 0.1 * ATR
    vol_spike_k: float = 1.05             # vol > 1.05 * SMA20
    session_start: int = 7                # 07:00
    session_end: int = 22                 # 22:59
    atr_tp_k: float = 1.2                 # partial TP at 1.2 ATR
    atr_trail_k: float = 0.5              # trailing with EMA20 +/- 0.5 ATR
    dca_max_adds: int = 2                 # total entries <= 3
    dca_gap_atr: float = 0.3              # each add after adverse move 0.3 ATR

class MultiTFTrendD1H4M15:
    """
    Kỳ vọng input df_dict gồm:
        df_dict = {
          "D1":  pd.DataFrame([time, open, high, low, close, (volume?)]).set_index(time),
          "H4":  ...,
          "M15": ...
        }
    Output:
        trades_df (DataFrame) & signals_df (DataFrame) với cột:
        ['Entry','Exit','Side','Entries','AvgEntry','ExitPrice','Return %','TP_half_hit']
        và bảng 'signals' gồm ['time','side','size','tp','sl','comment']
    """
    def __init__(self, params: MultiTFTrendParams = MultiTFTrendParams()):
        self.p = params

    # ----- utilities -----
    @staticmethod
    def _ema(series, span):
        return series.ewm(span=span, adjust=False).mean()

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
        delta = close.diff()
        up = delta.clip(lower=0); down = -delta.clip(upper=0)
        roll_up = up.ewm(alpha=1/n, adjust=False).mean()
        roll_down = down.ewm(alpha=1/n, adjust=False).mean().replace(0, np.nan)
        rs = roll_up/roll_down
        rsi = 100 - (100/(1+rs))
        return rsi

    def _add_indicators(self, df):
        df = df.copy()
        df["ema20"]  = self._ema(df["close"], 20)
        df["ema50"]  = self._ema(df["close"], 50)
        df["ema200"] = self._ema(df["close"], 200)
        df["atr14"]  = self._atr(df, 14)
        df["rsi14"]  = self._rsi(df["close"], 14)
        if "volume" in df.columns:
            df["vol_sma20"] = df["volume"].rolling(20).mean()
        return df

    def _session_ok(self, idx):
        h = idx.hour
        return (h >= self.p.session_start) & (h <= self.p.session_end)

    # ----- core -----
    def _prep_mtf(self, d1, h4, m15):
        d1 = self._add_indicators(d1); h4 = self._add_indicators(h4); m15 = self._add_indicators(m15)
        d1_str = (d1["ema50"]/d1["ema200"] - 1.0).abs() > self.p.d1_ema_spread_min
        d1_bias = np.where(d1["ema50"] > d1["ema200"], 1, -1)
        h4_bias = np.where(h4["ema20"] > h4["ema50"], 1, -1)
        m15["bias_d1"]   = pd.Series(d1_bias, index=d1.index).reindex(m15.index, method="ffill")
        m15["strong_d1"] = pd.Series(d1_str,   index=d1.index).reindex(m15.index, method="ffill").fillna(False)
        m15["bias_h4"]   = pd.Series(h4_bias,  index=h4.index).reindex(m15.index, method="ffill")
        m15["session_ok"]= self._session_ok(m15.index)
        return d1, h4, m15

    def _build_signals_m15(self, m15):
        has_vol = "vol_sma20" in m15.columns
        vol_spike = (m15["volume"] > self.p.vol_spike_k * m15["vol_sma20"]) if has_vol else pd.Series(True, index=m15.index)
        long_sig = (
            (m15["bias_d1"]>0) & m15["strong_d1"] &
            (m15["bias_h4"]>0) & (m15["ema20"]>m15["ema50"]) &
            (m15["rsi14"]>self.p.m15_rsi_long) &
            (m15["close"] > (m15["ema20"] + self.p.m15_break_k*m15["atr14"])) &
            vol_spike & m15["session_ok"]
        )
        short_sig = (
            (m15["bias_d1"]<0) & m15["strong_d1"] &
            (m15["bias_h4"]<0) & (m15["ema20"]<m15["ema50"]) &
            (m15["rsi14"]<self.p.m15_rsi_short) &
            (m15["close"] < (m15["ema20"] - self.p.m15_break_k*m15["atr14"])) &
            vol_spike & m15["session_ok"]
        )
        m15["long_signal"] = long_sig
        m15["short_signal"]= short_sig
        return m15

    def backtest(self, df_dict: dict, export_signals: bool = True):
        d1 = df_dict["D1"]; h4 = df_dict["H4"]; m15 = df_dict["M15"]
        d1,h4,m15 = self._prep_mtf(d1,h4,m15)
        m15 = self._build_signals_m15(m15)

        trades=[]; signals=[]
        in_pos=False; side=0
        entries=[]; entry_t=None
        tp_half=False; tp_level=None; stop=None; last_add=None

        for t,r in m15.iterrows():
            if not in_pos:
                if r["long_signal"] or r["short_signal"]:
                    side = 1 if r["long_signal"] else -1
                    in_pos=True; entries=[r["close"]]; entry_t=t; tp_half=False
                    last_add = entries[-1]
                    avg = np.mean(entries)
                    if side==1:
                        tp_level = avg + self.p.atr_tp_k * r["atr14"]
                        stop     = r["ema20"] - self.p.atr_trail_k * r["atr14"]
                    else:
                        tp_level = avg - self.p.atr_tp_k * r["atr14"]
                        stop     = r["ema20"] + self.p.atr_trail_k * r["atr14"]

                    if export_signals:
                        # size mặc định = 1 đơn vị/entry; bạn có thể map sang lot ngoài hệ thống
                        signals.append({"time": t, "side": "BUY" if side==1 else "SELL",
                                        "size": 1.0, "tp": tp_level, "sl": stop,
                                        "comment": "MTF-entry"})
            else:
                avg = np.mean(entries)
                gap = self.p.dca_gap_atr * r["atr14"]
                # DCA add tối đa 2 lần (tổng 3 entries)
                if len(entries)-1 < self.p.dca_max_adds:
                    if side==1 and r["low"] <= last_add - gap:
                        new_e = last_add - gap
                        entries.append(new_e); last_add=new_e
                        avg = np.mean(entries); tp_level = avg + self.p.atr_tp_k*r["atr14"]
                        if export_signals:
                            signals.append({"time": t, "side": "BUY", "size": 1.0,
                                            "tp": tp_level, "sl": r["ema20"] - self.p.atr_trail_k*r["atr14"],
                                            "comment": "MTF-DCA"})
                    if side==-1 and r["high"] >= last_add + gap:
                        new_e = last_add + gap
                        entries.append(new_e); last_add=new_e
                        avg = np.mean(entries); tp_level = avg - self.p.atr_tp_k*r["atr14"]
                        if export_signals:
                            signals.append({"time": t, "side": "SELL", "size": 1.0,
                                            "tp": tp_level, "sl": r["ema20"] + self.p.atr_trail_k*r["atr14"],
                                            "comment": "MTF-DCA"})

                # trailing & partial TP check
                if side==1:
                    stop = max(stop, r["ema20"] - self.p.atr_trail_k*r["atr14"])
                    if (not tp_half) and (r["high"] >= tp_level):
                        tp_half=True
                        if export_signals:
                            signals.append({"time": t, "side": "PARTIAL", "size": 0.5,
                                            "tp": np.nan, "sl": stop, "comment": "MTF-TP50"})
                    flip = (r["bias_d1"]<=0) or (r["bias_h4"]<=0) or (not r["strong_d1"])
                    stop_hit = r["low"] <= stop
                    if flip or stop_hit:
                        exit_px = stop if stop_hit else r["close"]
                        avg_exit = 0.5*tp_level + 0.5*exit_px if tp_half else exit_px
                        ret = (avg_exit/avg - 1.0)*100.0
                        trades.append({"Entry":entry_t,"Exit":t,"Side":"Long","Entries":len(entries),
                                       "AvgEntry":avg,"ExitPrice":avg_exit,"Return %":ret,"TP_half_hit":tp_half})
                        in_pos=False

                else:
                    stop = min(stop, r["ema20"] + self.p.atr_trail_k*r["atr14"])
                    if (not tp_half) and (r["low"] <= tp_level):
                        tp_half=True
                        if export_signals:
                            signals.append({"time": t, "side": "PARTIAL", "size": 0.5,
                                            "tp": np.nan, "sl": stop, "comment": "MTF-TP50"})
                    flip = (r["bias_d1"]>=0) or (r["bias_h4"]>=0) or (not r["strong_d1"])
                    stop_hit = r["high"] >= stop
                    if flip or stop_hit:
                        exit_px = stop if stop_hit else r["close"]
                        avg_exit = 0.5*tp_level + 0.5*exit_px if tp_half else exit_px
                        ret = ((avg/avg_exit) - 1.0)*100.0
                        trades.append({"Entry":entry_t,"Exit":t,"Side":"Short","Entries":len(entries),
                                       "AvgEntry":avg,"ExitPrice":avg_exit,"Return %":ret,"TP_half_hit":tp_half})
                        in_pos=False

        trades_df  = pd.DataFrame(trades)
        signals_df = pd.DataFrame(signals) if export_signals else pd.DataFrame()
        return trades_df, signals_df
