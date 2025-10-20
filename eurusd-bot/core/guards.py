import pandas as pd
from datetime import datetime, timedelta, date
import pytz

def within_session(now, start_end):
    s, e = [datetime.combine(now.date(), pd.to_datetime(t).time()).replace(tzinfo=now.tzinfo) for t in start_end]
    return s <= now <= e

def news_guard(now, csv_path, window_min=60):
    if not csv_path: return False
    try:
        df = pd.read_csv(csv_path)
    except Exception:
        return False
    for _, r in df.iterrows():
        if str(r.get("impact", "")).lower() != "red":
            continue
        t = pd.to_datetime(f"{r['date']} {r['time']}").tz_localize(now.tzinfo)
        if abs((now - t).total_seconds()) <= window_min * 60:
            return True
    return False

def current_spread_pts(mt, symbol):
    tick = mt.tick(symbol); si = mt.symbol_info(symbol)
    if not tick or not si: return None
    return int(round((tick.ask - tick.bid) / si.point))

def spread_guard(mt, symbol, max_spread_pts, dynamic=None, now=None):
    """dynamic: dict {"HH:MM-HH:MM": pts}. If matched, overrides max_spread_pts."""
    pts = max_spread_pts
    if dynamic and now:
        now_str = now.strftime("%H:%M")
        for rng, v in dynamic.items():
            s, e = rng.split("-")
            if s <= now_str <= e:
                pts = v
    cur = current_spread_pts(mt, symbol)
    if cur is None: return True
    return cur > pts

def rollover_guard(now, start_end):
    return within_session(now, start_end)

# --- DST helpers (UK) ---
def is_uk_bst(d: date) -> bool:
    """BST starts last Sunday in March, ends last Sunday in October."""
    from calendar import monthcalendar, SUNDAY
    def last_sun(year, month):
        cal = monthcalendar(year, month)
        return max(week[SUNDAY] for week in cal if week[SUNDAY] != 0)
    y = d.year
    bst_start = date(y, 3, last_sun(y, 3))  # last Sunday of March
    bst_end   = date(y, 10, last_sun(y, 10)) # last Sunday of Oct
    return bst_start <= d < bst_end