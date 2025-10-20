# core/logger.py
from __future__ import annotations
import csv, json
from pathlib import Path
from datetime import datetime
import pytz

ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)

TRADES_CSV = LOG_DIR / "trades.csv"
STATE_JSON  = LOG_DIR / "state.json"

def _ensure_csv():
    if not TRADES_CSV.exists():
        with TRADES_CSV.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["closed_at","symbol","side","qty","entry","exit","profit","fees","r","ticket","magic","comment"])

def append_trade(row: dict):
    _ensure_csv()
    with TRADES_CSV.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            row.get("closed_at"),
            row.get("symbol"),
            row.get("side"),
            row.get("qty"),
            row.get("entry"),
            row.get("exit"),
            row.get("profit"),
            row.get("fees", 0.0),
            row.get("r"),
            row.get("ticket"),
            row.get("magic"),
            row.get("comment",""),
        ])

def load_state():
    if STATE_JSON.exists():
        try:
            return json.loads(STATE_JSON.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"last_deal_id": 0, "today_R": 0.0, "open_risk_usd": {}}

def save_state(s: dict):
    STATE_JSON.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")

def today_key(tz="Asia/Ho_Chi_Minh"):
    t = datetime.now(pytz.timezone(tz))
    return t.strftime("%Y-%m-%d")
