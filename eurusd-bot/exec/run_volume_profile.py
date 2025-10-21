# exec/run_volume_profile.py
# LIVE executor for Volume Profile Strategy (EURUSDm)
import sys, os
from pathlib import Path
import yaml, pytz
from datetime import datetime, time as dtime
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

def load_yaml(p): 
    return yaml.safe_load((ROOT/p).open("r", encoding="utf-8"))

cmn = load_yaml("config/common.yaml")
vp_cfg = load_yaml("config/volume_profile.yaml")

from core.mt5_adapter import MT5
from core.guards import within_session, news_guard, spread_guard, rollover_guard
from core.risk import size_from_pct
from strategies.volume_profile import build_volume_profile_signal
from core.notifier import TelegramNotifier
from core.logger import append_trade, load_state, save_state, today_key

tz = pytz.timezone(cmn["timezone"])
mt = MT5(cmn["timezone"]); mt.init()
si = mt.symbol_info(cmn["symbol"])

MAGIC = 271002  # Magic riêng cho Volume Profile strategy
tg = None
if cmn.get("telegram", {}).get("enable_notifications"):
    tg = TelegramNotifier(
        bot_token=cmn["telegram"]["bot_token"], 
        chat_ids=cmn["telegram"]["chat_ids"], 
        cooldown_sec=cmn["telegram"].get("cooldown_sec", 90),
        bot_name=cmn["telegram"].get("bot_name", "eurusd-bot"),
        label=cmn["telegram"].get("label", "[EURUSD VP]")
    )

STATE = load_state()

def now_local(): return datetime.now(tz)

def is_trading_hours():
    """Kiểm tra giờ giao dịch theo config"""
    n = now_local()
    hour = n.hour
    start_hour = vp_cfg.get("trade_start_hour", 7)
    end_hour = vp_cfg.get("trade_end_hour", 19)
    return start_hour <= hour < end_hour

def risk_usd_from(lot, sl_dist_price):
    """Tính risk USD từ lot size và SL distance - tương thích với framework"""
    ticks = abs(sl_dist_price) / si.trade_tick_size
    return float(ticks * si.trade_tick_value * lot)

def place_volume_profile_order(sig):
    """Đặt lệnh theo tín hiệu Volume Profile - tương thích với framework"""
    direction = sig["signal"]
    entry_price = sig["entry_price"]
    stop_loss = sig["stop_loss"]
    take_profit = sig["take_profit"]
    sl_distance = sig["sl_distance"]
    risk_per_trade = sig["risk_per_trade"]
    
    # Tính volume sử dụng framework function
    account_info = mt.account_summary()
    equity = account_info.get("equity", 10000)
    volume = size_from_pct(equity, sl_distance, si, risk_per_trade * 100)
    
    # Tính risk USD theo framework hiện tại
    risk_amount = risk_usd_from(volume, sl_distance)
    
    # Lưu risk dự kiến theo format framework
    STATE.setdefault("open_risk_usd", {})
    STATE["open_risk_usd"]["planned"] = risk_amount
    save_state(STATE)
    
    # Hủy pending orders cũ
    mt.cancel_pendings(symbol=cmn["symbol"], magic=MAGIC)
    
    # Đặt lệnh market (Volume Profile dùng market orders, khác với ORB dùng pending)
    if direction == "long":
        result = mt.buy(volume, entry_price, sl=stop_loss, tp=take_profit, magic=MAGIC, comment="vp_long")
    else:
        result = mt.sell(volume, entry_price, sl=stop_loss, tp=take_profit, magic=MAGIC, comment="vp_short")
    
    if result and tg:
        # Gửi thông báo tín hiệu theo format framework
        tg.send_trade_signal(
            signal_type=f"VOLUME PROFILE {sig['signal_type'].upper()}",
            symbol=cmn["symbol"],
            price=entry_price,
            direction=direction.upper(),
            volume=volume,
            sl=stop_loss,
            tp=take_profit,
            risk_usd=risk_amount,
            reason=f"HVN bounce/breakout, Trend: {sig['trend_bias']}"
        )
        
        # Gửi thông tin chi tiết
        hvn_info = ", ".join([f"{h:.5f}" for h in sig["hvn_levels"][:3]])  # Top 3 HVN
        tg.send_html(
            f"📊 <b>Volume Profile Signal</b>\n"
            f"└ Type: <b>{sig['signal_type'].upper()}</b>\n"
            f"└ Direction: <b>{direction.upper()}</b>\n"
            f"└ Entry: <code>{entry_price:.5f}</code>\n"
            f"└ SL: <code>{stop_loss:.5f}</code>\n"
            f"└ TP: <code>{take_profit:.5f}</code>\n"
            f"└ Volume: <b>{volume:.2f}</b>\n"
            f"└ HVN Levels: <code>{hvn_info}</code>\n"
            f"└ Trend: <b>{sig['trend_bias'].upper()}</b>",
            key="vp_signal", force=True
        )
    
    return result

def sync_closed_deals():
    """Đưa các deals 'closed' mới vào trades.csv và cập nhật R ngày."""
    import MetaTrader5 as mt5
    last_id = int(STATE.get("last_deal_id_vp", 0))
    
    from datetime import timedelta
    utcnow = datetime.now(pytz.UTC)
    deals = mt5.history_deals_get(utcnow - timedelta(days=7), utcnow) or []
    deals = [d for d in deals if d.symbol==cmn["symbol"] and (d.magic==MAGIC)]
    deals.sort(key=lambda d: d.ticket)
    new = [d for d in deals if d.ticket > last_id and d.entry == mt5.DEAL_ENTRY_OUT]
    if not new: return
    
    daily_profit = 0.0
    daily_trades = 0
    
    for d in new:
        rid = str(d.position_id)
        risk_usd = STATE.get("open_risk_usd", {}).pop(rid, STATE.get("open_risk_usd", {}).get("planned", 0.0))
        R = (d.profit or 0.0) / (risk_usd or 1.0)
        profit = float(d.profit or 0.0)
        
        side = "BUY" if d.type==mt5.ORDER_TYPE_BUY else "SELL"
        append_trade({
            "closed_at": datetime.fromtimestamp(d.time, tz=pytz.UTC).astimezone(tz).isoformat(),
            "symbol": d.symbol, "side": side, "qty": d.volume,
            "entry": "", "exit": "", "profit": profit,
            "fees": float(d.commission or 0.0) + float(d.swap or 0.0),
            "r": round(R, 3), "ticket": d.position_id, "magic": d.magic, "comment": d.comment
        })
        
        daily_profit += profit
        daily_trades += 1
        
        k = today_key(cmn["timezone"])
        if STATE.get("today_key_vp") != k:
            STATE["today_key_vp"] = k; STATE["today_R_vp"] = 0.0
        STATE["today_R_vp"] = float(STATE.get("today_R_vp", 0.0) + R)
        STATE["last_deal_id_vp"] = int(d.ticket)
    
    # Gửi thông báo lợi nhuận
    if daily_profit > 0 and tg:
        tg.send_trade_closed(
            symbol=cmn["symbol"],
            direction="PROFIT",
            volume=0.01,
            entry_price=0.0,
            exit_price=0.0,
            profit=daily_profit,
            ticket=0,
            duration=f"{daily_trades} VP trades"
        )
    
    save_state(STATE)

def main_once(debug=True):
    n = now_local()
    
    # Sync deals
    sync_closed_deals()
    
    # Kiểm tra daily stop R
    k = today_key(cmn["timezone"])
    if STATE.get("today_key_vp") != k:
        STATE["today_key_vp"] = k; STATE["today_R_vp"] = 0.0; save_state(STATE)
    
    limit_plus = float(vp_cfg.get("daily_stop_R", 2.0))
    limit_minus = float(vp_cfg.get("daily_stop_R", 2.0))
    todayR = float(STATE.get("today_R_vp", 0.0))
    
    if todayR >= limit_plus or todayR <= -limit_minus:
        if tg: 
            tg.send_risk_alert(
                alert_type="Volume Profile Daily Stop",
                current_value=todayR,
                limit_value=limit_plus if todayR >= limit_plus else -limit_minus,
                action="VP trading paused"
            )
        if debug: print(f"[VP] daily stop hit {todayR:.2f}R")
        return
    
    # Kiểm tra giờ giao dịch
    if not is_trading_hours():
        if debug: print("[VP] outside trading hours")
        return
    
    # GUARDS
    if news_guard(n, cmn["news_manual_csv"], vp_cfg.get("news_window_min", 30)):
        if debug: print("[VP] blocked news")
        return
    if spread_guard(mt, cmn["symbol"], cmn["max_spread_pts"]):
        if debug: print("[VP] blocked spread")
        return
    if cmn.get("rollover_lock") and rollover_guard(n, cmn["rollover_range_local"]):
        if debug: print("[VP] blocked rollover")
        return
    
    # Kiểm tra position hiện tại
    pos = mt.find_open_position(cmn["symbol"], magic=MAGIC)
    if pos:
        # Nếu có position và chưa ghi risk_usd cho ticket -> ghi
        if str(pos.ticket) not in STATE.get("open_risk_usd", {}):
            # Ước tính sl_dist theo SL hiện tại
            if pos.sl and pos.sl > 0:
                sl_dist = (pos.price_open - pos.sl) if pos.type==0 else (pos.sl - pos.price_open)
                risk_usd = risk_usd_from(pos.volume, sl_dist)
            else:
                # fallback: dùng planned nếu chưa có SL
                risk_usd = STATE.get("open_risk_usd", {}).get("planned", 0.0)
            STATE.setdefault("open_risk_usd", {})[str(pos.ticket)] = float(abs(risk_usd))
            save_state(STATE)
        
        # Hủy tất cả pending còn lại của magic này
        mt.cancel_pendings(symbol=cmn["symbol"], magic=MAGIC)
        
        # Volume Profile không cần trailing stop (khác với ORB)
        # Vì đã có SL/TP cố định từ strategy
        if debug: print("[VP] position already open, no trailing needed")
        return
    
    # Lấy dữ liệu và tạo tín hiệu
    df = mt.ohlc(cmn["symbol"], vp_cfg["timeframe"], bars=vp_cfg.get("profile_lookback", 100) + 50)
    if df.empty:
        if debug: print("[VP] no data")
        return
    
    # Cập nhật account balance trong config
    account_info = mt.account_summary()
    vp_cfg["account_balance"] = account_info.get("balance", 10000)
    
    sig = build_volume_profile_signal(df, vp_cfg)
    if not sig:
        if debug: print("[VP] no signal")
        return
    
    # Đặt lệnh
    result = place_volume_profile_order(sig)
    if result:
        if debug: print(f"[VP] order placed: {sig['signal']} at {sig['entry_price']}")
    
    # Volume Profile không cần session end management như ORB
    # Vì sử dụng market orders với SL/TP cố định

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["once","loop"], default="loop")
    ap.add_argument("--interval", type=int, default=60)  # Check every minute for H1
    args = ap.parse_args()
    
    if tg:
        tg.send_session_status(
            status="STARTED",
            reason=f"Volume Profile strategy started for {cmn['symbol']}"
        )
        tg.send_html(f"📊 <b>Volume Profile Bot</b> · LIVE started · {cmn['symbol']}", key="vp_boot", force=True)
    
    if args.mode == "once":
        main_once(debug=True)
    else:
        while True:
            try:
                main_once(debug=True)
            except Exception as e:
                print("[VP ERROR]", e)
                if tg: 
                    tg.send_error_alert(
                        error_type="Volume Profile Error",
                        error_message=str(e)[:100],
                        context="VP trading loop"
                    )
            time.sleep(args.interval)
