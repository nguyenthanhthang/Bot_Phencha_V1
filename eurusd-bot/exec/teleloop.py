# exec/teleloop.py  (bản tối ưu tốc độ)
import time, requests, yaml, json
from pathlib import Path
from datetime import datetime
import pytz
from core.stats import load_trades, period_stats, render_table
from core.mt5_adapter import MT5

ROOT = Path(__file__).resolve().parents[1]
cmn = yaml.safe_load((ROOT/"config/common.yaml").open("r", encoding="utf-8"))
BOT = cmn["telegram"]["bot_token"]
CHAT_IDS = cmn["telegram"]["chat_ids"]
TZ = cmn.get("timezone","Asia/Ho_Chi_Minh")
SYMBOL = cmn.get("symbol")
BASE = f"https://api.telegram.org/bot{BOT}"

mt = MT5(TZ); mt.init()

# Tạo session để tái sử dụng kết nối
session = requests.Session()
session.headers.update({"Connection": "keep-alive"})

# Cache cho stats để tránh đọc CSV mỗi lần
STATS_CACHE = {"last_update": 0, "data": None}
CACHE_TTL = 30  # 30 giây

def send_html(chat_id, html):
    try:
        session.post(f"{BASE}/sendMessage",
            data={"chat_id":chat_id,"text":html,"parse_mode":"HTML","disable_web_page_preview":True},
            timeout=5)  # Giảm timeout xuống 5s
    except Exception as e:
        print(f"[TELEGRAM ERROR] {e}")
        # Không crash, chỉ log lỗi

def get_cached_stats():
    """Lấy stats từ cache hoặc cập nhật nếu cần"""
    now = time.time()
    if now - STATS_CACHE["last_update"] > CACHE_TTL:
        try:
            df = load_trades(str(ROOT/"logs/trades.csv"), TZ)
            stats = period_stats(df, datetime.now(pytz.timezone(TZ)))
            STATS_CACHE["data"] = stats
            STATS_CACHE["last_update"] = now
        except Exception as e:
            print(f"[CACHE ERROR] {e}")
            # Trả về stats mặc định nếu lỗi
            STATS_CACHE["data"] = {
                "Today": {"n": 0, "pnl": 0.0, "R": 0.0},
                "This Week": {"n": 0, "pnl": 0.0, "R": 0.0},
                "Last Week": {"n": 0, "pnl": 0.0, "R": 0.0},
                "This Month": {"n": 0, "pnl": 0.0, "R": 0.0},
                "Last Month": {"n": 0, "pnl": 0.0, "R": 0.0},
                "YTD": {"n": 0, "pnl": 0.0, "R": 0.0}
            }
            STATS_CACHE["last_update"] = now
    return STATS_CACHE["data"]

def fmt_money(x): 
    return f"{x:.2f}"

def render_positions(positions):
    if not positions:
        return "<i>No positions</i>"
    # tổng hợp
    pnl = sum(p["profit"] for p in positions)
    # bảng gọn với căn chỉnh đều
    lines = [("Ticket","Side","Vol","Price","P/L")]
    for p in positions:
        lines.append((
            str(p["ticket"]), p["type"], f"{p['volume']:.2f}",
            f"{p['price']:.5f}", fmt_money(p["profit"])
        ))
    # Fixed widths for better alignment
    widths = [8, 8, 6, 10, 8]
    table_lines = []
    for row in lines:
        line_parts = []
        for i, cell in enumerate(row):
            if i == 0:  # Ticket - left align
                line_parts.append(cell.ljust(widths[i]))
            else:  # Numbers - right align
                line_parts.append(cell.rjust(widths[i]))
        table_lines.append("  ".join(line_parts))
    return f"<pre>{chr(10).join(table_lines)}</pre>\n<b>Total:</b> {fmt_money(pnl)} $"

def render_orders(orders):
    if not orders:
        return "<i>No orders</i>"
    lines = [("Ticket","Type","Vol","Price")]
    for o in orders:
        lines.append((
            str(o["ticket"]), o["type"], f"{o['volume']:.2f}",
            f"{o['price']:.5f}"
        ))
    # Fixed widths for better alignment
    widths = [8, 10, 6, 10]
    table_lines = []
    for row in lines:
        line_parts = []
        for i, cell in enumerate(row):
            if i == 0:  # Ticket - left align
                line_parts.append(cell.ljust(widths[i]))
            else:  # Numbers - right align
                line_parts.append(cell.rjust(widths[i]))
        table_lines.append("  ".join(line_parts))
    return f"<pre>{chr(10).join(table_lines)}</pre>"

def main():
    offset = None
    # Send ready message to all chats
    for chat_id in CHAT_IDS:
        send_html(chat_id, 
            "✅ <b>eurusd-bot</b> ready\n"
            "<pre>"
            "Commands:\n"
            "/profit         📈 P&L stats\n"
            "/open           🟢 Positions\n"
            "/pendings       ⏳ Orders\n"
            "/equity         💼 Account\n"
            "/flat           🛑 Close all\n"
            "/cancelpendings 🧹 Cancel orders"
            "</pre>"
        )
    while True:
        try:
            # Long-poll nhanh với timeout nhỏ
            params = {"offset": offset, "timeout": 20, "allowed_updates": ["message"]}
            r = session.get(f"{BASE}/getUpdates", params=params, timeout=25)
            data = r.json()
            
            for upd in data.get("result", []):
                offset = upd["update_id"] + 1
                msg = upd.get("message") or upd.get("edited_message")
                if not msg: continue
                chat_id = msg["chat"]["id"]
                
                # Check if message is from allowed chat
                if chat_id not in CHAT_IDS:
                    continue
                    
                text = (msg.get("text") or "").strip().lower()

                # /profit - dùng cache để phản hồi nhanh
                if text.startswith("/profit"):
                    stats = get_cached_stats()
                    if stats:
                        table = render_table(stats)
                        now = datetime.now(pytz.timezone(TZ))
                        header = f"📈 <b>eurusd-bot</b> · {SYMBOL}\n<code>{now.strftime('%H:%M %d/%m')}</code>\n"
                        send_html(chat_id, header + table)
                    else:
                        send_html(chat_id, "❌ Không thể tải dữ liệu")
                    continue

                # /open  (vị thế đang mở)
                if text.startswith("/open"):
                    pos = mt.list_positions(symbol=None, tz=TZ)  # hoặc symbol=SYMBOL để lọc
                    html = f"🟢 <b>eurusd-bot</b> · Positions\n{render_positions(pos)}"
                    send_html(chat_id, html); continue

                # /pendings  (lệnh chờ)
                if text.startswith("/pendings"):
                    od = mt.list_pendings(symbol=None, tz=TZ)
                    html = f"⏳ <b>eurusd-bot</b> · Orders\n{render_orders(od)}"
                    send_html(chat_id, html); continue

                # /equity — xem Balance/Equity/Margin
                if text.startswith("/equity"):
                    s = mt.account_summary()
                    html = (
                        "💼 <b>eurusd-bot</b> · Account\n"
                        "<pre>"
                        f"Balance: ${s.get('balance',0):.2f}\n"
                        f"Equity : ${s.get('equity',0):.2f}\n"
                        f"Margin : ${s.get('margin',0):.2f}\n"
                        f"Free   : ${s.get('free_margin',0):.2f}"
                        "</pre>"
                    )
                    send_html(chat_id, html); continue

                # /cancelpendings — hủy toàn bộ pending của symbol/magic
                if text.startswith("/cancelpendings"):
                    count = mt.cancel_pendings(symbol=SYMBOL)  # hoặc truyền magic nếu muốn
                    send_html(chat_id, f"🧹 <b>eurusd-bot</b> · Cancelled <b>{count}</b> orders"); continue

                # /flat — đóng tất cả vị thế hiện tại
                if text.startswith("/flat"):
                    n = mt.close_all_positions(symbol=SYMBOL)
                    send_html(chat_id, f"🛑 <b>eurusd-bot</b> · Closed <b>{n}</b> positions"); continue

        except Exception as e:
            print(f"[TELEGRAM POLL ERROR] {e}")
            time.sleep(0.5)  # Chỉ backoff ngắn khi lỗi

if __name__ == "__main__":
    main()