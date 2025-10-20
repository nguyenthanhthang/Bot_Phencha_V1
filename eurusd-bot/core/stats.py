# core/stats.py
from __future__ import annotations
import pandas as pd
from datetime import datetime, timedelta
import pytz

def load_trades(csv_path="logs/trades.csv", tz="Asia/Ho_Chi_Minh"):
    try:
        df = pd.read_csv(csv_path)
    except FileNotFoundError:
        return pd.DataFrame(columns=["closed_at","symbol","side","qty","entry","exit","profit","fees","r"])
    if df.empty: return df
    df["closed_at"] = pd.to_datetime(df["closed_at"], utc=True, errors="coerce").dt.tz_convert(pytz.timezone(tz))
    df["profit"] = pd.to_numeric(df["profit"], errors="coerce").fillna(0.0)
    df["fees"]   = pd.to_numeric(df.get("fees", 0.0), errors="coerce").fillna(0.0)
    if "r" in df: df["r"] = pd.to_numeric(df["r"], errors="coerce").fillna(0.0)
    return df.dropna(subset=["closed_at"])

def _sum(df): 
    pnl_sum = float(df["profit"].sum()) if len(df) > 0 else 0.0
    r_sum = float(df.get("r", pd.Series(dtype=float)).sum()) if "r" in df and len(df) > 0 else 0.0
    return dict(n=len(df), pnl=round(pnl_sum, 2), R=round(r_sum, 2) if r_sum != 0.0 else None)

def period_stats(df, now):
    # mốc thời gian
    start_year = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    start_month= now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    start_prev_month = (start_month - pd.offsets.MonthBegin(1)).to_pydatetime().replace(tzinfo=now.tzinfo)
    end_prev_month   = start_month - timedelta(seconds=1)
    # tuần ISO (thứ 2–CN)
    week_start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    last_week_start = week_start - timedelta(days=7)
    last_week_end   = week_start - timedelta(seconds=1)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    s = {
        "Today":     _sum(df[df["closed_at"] >= today_start]),
        "This Week": _sum(df[(df["closed_at"] >= week_start) & (df["closed_at"] <= now)]),
        "Last Week": _sum(df[(df["closed_at"] >= last_week_start) & (df["closed_at"] <= last_week_end)]),
        "This Month":_sum(df[(df["closed_at"] >= start_month) & (df["closed_at"] <= now)]),
        "Last Month":_sum(df[(df["closed_at"] >= start_prev_month) & (df["closed_at"] <= end_prev_month)]),
        "YTD":       _sum(df[(df["closed_at"] >= start_year) & (df["closed_at"] <= now)]),
    }
    return s

def render_table(stats: dict[str,dict]):
    # tạo bảng monospace với khoảng cách đều
    rows = [("Period","Trades","PnL($)","R")]
    for k in ["Today","This Week","Last Week","This Month","Last Month","YTD"]:
        v = stats.get(k, {})
        r = v.get("R")
        pnl = v.get('pnl', 0)
        pnl_str = f"{pnl:+.2f}" if pnl != 0 else "0.00"  # Hiển thị dấu + cho lãi, - cho lỗ
        r_str = f"{r:+.2f}" if r is not None and r != 0 else ("" if r is None else "0.00")
        rows.append((k, str(v.get("n",0)), pnl_str, r_str))
    # căn cột với khoảng cách đều
    widths = [12, 8, 10, 8]  # Fixed widths for better alignment
    lines = []
    for row in rows:
        line_parts = []
        for i, cell in enumerate(row):
            if i == 0:  # Period column - left align
                line_parts.append(cell.ljust(widths[i]))
            else:  # Number columns - right align
                line_parts.append(cell.rjust(widths[i]))
        lines.append("  ".join(line_parts))  # 2 spaces between columns
    return "<pre>" + "\n".join(lines) + "</pre>"
