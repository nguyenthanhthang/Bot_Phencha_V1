# exec/run_live.py
# LIVE executor for London ORB (EURUSDm)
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
orb = load_yaml("config/london_orb.yaml")

from core.mt5_adapter import MT5
from core.guards import within_session, news_guard, spread_guard, rollover_guard, is_uk_bst
from core.risk import size_from_pct
from strategies.london_orb import build_orb_signal
from core.notifier import TelegramNotifier
from core.logger import append_trade, load_state, save_state, today_key

tz = pytz.timezone(cmn["timezone"])
mt = MT5(cmn["timezone"]); mt.init()
si = mt.symbol_info(cmn["symbol"])

MAGIC = 271001  # magic riêng cho bot này
tg = None
if cmn.get("telegram", {}).get("enable_notifications"):
    tg = TelegramNotifier(
        bot_token=cmn["telegram"]["bot_token"], 
        chat_ids=cmn["telegram"]["chat_ids"], 
        cooldown_sec=cmn["telegram"].get("cooldown_sec", 90),
        bot_name=cmn["telegram"].get("bot_name", "eurusd-bot"),
        label=cmn["telegram"].get("label", "[EURUSD LIVE]")
    )

STATE = load_state()

def now_local(): return datetime.now(tz)

def resolve_session(n):
    return orb["trade_session_local"] if orb.get("auto_uk_dst", False) and is_uk_bst(n.date()) else orb.get("trade_session_local_gmt", orb["trade_session_local"])

def session_time(s):  # "HH:MM" -> datetime today
    return [datetime.combine(now_local().date(), dtime.fromisoformat(t)).replace(tzinfo=tz) for t in s]

def trail_to(price_last, pos_type, atr, mult):
    if pos_type == 'BUY':
        return max(price_last - mult*atr, 0)
    else:
        return price_last + mult*atr

def risk_usd_from(lot, sl_dist_price):
    # chuyển sl_dist (giá) -> ticks -> usd
    ticks = abs(sl_dist_price) / si.trade_tick_size
    return float(ticks * si.trade_tick_value * lot)

def place_both(sig, atr):
    # Fixed lot size for safe operation
    lot = 0.01  # Fixed 0.01 lot
    sl_dist = orb["sl_atr_mult"] * atr
    # đặt SL giá tuyệt đối
    buy_sl  = sig['entry_buy']  - sl_dist
    sell_sl = sig['entry_sell'] + sl_dist

    # lưu risk dự kiến cho hôm nay
    risk_usd = risk_usd_from(lot, sl_dist)
    STATE.setdefault("open_risk_usd", {})
    STATE["open_risk_usd"]["planned"] = risk_usd   # dự kiến mỗi lệnh
    save_state(STATE)

    mt.cancel_pendings(symbol=cmn["symbol"], magic=MAGIC)
    r1 = mt.place_stop(cmn["symbol"], "BUY_STOP",  sig['entry_buy'],  lot, sl=buy_sl,  magic=MAGIC, comment="orb_buy")
    r2 = mt.place_stop(cmn["symbol"], "SELL_STOP", sig['entry_sell'], lot, sl=sell_sl, magic=MAGIC, comment="orb_sell")
    if tg:
        # Send trade signal notification
        tg.send_trade_signal(
            signal_type="LONDON ORB",
            symbol=cmn["symbol"],
            price=sig['entry_buy'],
            direction="BUY_STOP",
            volume=lot,
            sl=buy_sl,
            tp=sig.get('tp_buy', sig['entry_buy'] + 0.00175),
            risk_usd=risk_usd,
            reason="ATR breakout + ADX > 25"
        )
        
        # Also send detailed order info
        tg.send_html(
            "🧩 <b>eurusd-bot</b> · Orders placed\n"
            "<pre>"
            f"BUY_STOP  {sig['entry_buy']:.5f}  SL {buy_sl:.5f}\n"
            f"SELL_STOP {sig['entry_sell']:.5f} SL {sell_sl:.5f}\n"
            f"Lot: {lot:.2f} | Magic: {MAGIC}"
            "</pre>",
            key="placed", force=True
        )

def mt5_equity():
    import MetaTrader5 as mt5
    acc = mt5.account_info()
    return float(getattr(acc,"equity", 0.0)) if acc else 0.0

def sync_closed_deals():
    """Đưa các deals 'closed' mới vào trades.csv và cộng R ngày."""
    import MetaTrader5 as mt5
    last_id = int(STATE.get("last_deal_id", 0))
    # lấy từ 7 ngày gần đây để chắc ăn
    from datetime import timedelta
    utcnow = datetime.now(pytz.UTC)
    deals = mt5.history_deals_get(utcnow - timedelta(days=7), utcnow) or []
    deals = [d for d in deals if d.symbol==cmn["symbol"] and (d.magic==MAGIC)]
    deals.sort(key=lambda d: d.ticket)
    new = [d for d in deals if d.ticket > last_id and d.entry == mt5.DEAL_ENTRY_OUT]
    if not new: return
    
    # Track daily profit for notifications
    daily_profit = 0.0
    daily_trades = 0
    
    for d in new:
        # tìm risk_usd theo ticket position nếu có
        rid = str(d.position_id)
        risk_usd = STATE.get("open_risk_usd", {}).pop(rid, STATE.get("open_risk_usd", {}).get("planned", 0.0))
        R = (d.profit or 0.0) / (risk_usd or 1.0)
        profit = float(d.profit or 0.0)
        
        # ghi CSV
        side = "BUY" if d.type==mt5.ORDER_TYPE_BUY else "SELL"
        append_trade({
            "closed_at": datetime.fromtimestamp(d.time, tz=pytz.UTC).astimezone(tz).isoformat(),
            "symbol": d.symbol, "side": side, "qty": d.volume,
            "entry": "", "exit": "", "profit": profit,
            "fees": float(d.commission or 0.0) + float(d.swap or 0.0),
            "r": round(R, 3), "ticket": d.position_id, "magic": d.magic, "comment": d.comment
        })
        
        # Track daily stats
        daily_profit += profit
        daily_trades += 1
        
        # cộng R ngày
        k = today_key(cmn["timezone"])
        if STATE.get("today_key") != k:
            STATE["today_key"] = k; STATE["today_R"] = 0.0
        STATE["today_R"] = float(STATE.get("today_R", 0.0) + R)
        STATE["last_deal_id"] = int(d.ticket)
    
    # Send profit notification if profitable
    if daily_profit > 0 and tg:
        # Load today's total profit from CSV
        from core.stats import load_trades, period_stats
        df = load_trades(str(ROOT/"logs/trades.csv"), cmn["timezone"])
        now = now_local()
        stats = period_stats(df, now)
        today_stats = stats.get("Today", {})
        total_today_usd = today_stats.get("pnl", 0.0)
        
        # Send enhanced profit notification
        tg.send_trade_closed(
            symbol=cmn["symbol"],
            direction="PROFIT",
            volume=0.01,
            entry_price=0.0,  # Not applicable for daily summary
            exit_price=0.0,   # Not applicable for daily summary
            profit=daily_profit,
            ticket=0,  # Not applicable for daily summary
            duration=f"{daily_trades} trades"
        )
        
        # Also send detailed daily summary
        tg.send_html(
            f"💰 <b>eurusd-bot</b> · Hôm nay đã lụm được <b>${daily_profit:.2f}</b>\n"
            f"└ Tổng bạc hôm nay: <b>${total_today_usd:.2f}</b>\n"
            f"└ Trades: <b>{daily_trades}</b> | Time: <code>{now_local().strftime('%H:%M')}</code>",
            key="daily_profit", force=True
        )
    
    save_state(STATE)

def send_daily_summary():
    """Gửi thông báo tổng kết cuối ngày nếu có lãi"""
    if not tg: return
    
    # Load today's trades
    from core.stats import load_trades, period_stats
    df = load_trades(str(ROOT/"logs/trades.csv"), cmn["timezone"])
    now = now_local()
    stats = period_stats(df, now)
    today_stats = stats.get("Today", {})
    
    if today_stats.get("pnl", 0) > 0:
        # Send enhanced daily summary
        tg.send_daily_summary(
            total_trades=today_stats.get('n', 0),
            winning_trades=today_stats.get('wins', 0),
            total_profit=today_stats.get('pnl', 0),
            win_rate=today_stats.get('win_rate', 0),
            best_trade=today_stats.get('best', 0),
            worst_trade=today_stats.get('worst', 0)
        )
        
        # Also send detailed summary
        tg.send_html(
            f"🎯 <b>eurusd-bot</b> · Tổng kết ngày\n"
            f"└ Hôm nay đã lụm được: <b>${today_stats.get('pnl', 0):.2f}</b>\n"
            f"└ Tổng bạc hôm nay: <b>${today_stats.get('pnl', 0):.2f}</b>\n"
            f"└ Số trades: <b>{today_stats.get('n', 0)}</b>\n"
            f"└ Time: <code>{now.strftime('%H:%M %d/%m')}</code>",
            key="daily_summary", force=True
        )

def main_once(debug=True):
    n = now_local()
    sess = resolve_session(n)

    # sync deals -> log + cập nhật today_R
    sync_closed_deals()

    # kiểm tra daily stop R
    k = today_key(cmn["timezone"])
    if STATE.get("today_key") != k:
        STATE["today_key"] = k; STATE["today_R"] = 0.0; save_state(STATE)

    limit_plus  = float(orb.get("block_after_profit_R", cmn["risk"].get("daily_stop_R", 2.0)))
    limit_minus = float(orb.get("block_after_loss_R" , cmn["risk"].get("daily_stop_R", 2.0)))
    todayR = float(STATE.get("today_R", 0.0))
    if todayR >= limit_plus or todayR <= -limit_minus:
        if tg: 
            # Send risk alert for daily stop
            tg.send_risk_alert(
                alert_type="Daily Stop Loss Reached",
                current_value=todayR,
                limit_value=limit_plus if todayR >= limit_plus else -limit_minus,
                action="Trading paused until next day"
            )
            # Also send simple notification
            tg.send_html(f"⛔ <b>eurusd-bot</b> · Daily stop: <b>{todayR:.2f}R</b>", key="daily_stop")
        if debug: print(f"[LIVE] daily stop hit {todayR:.2f}R")
        return

    # GUARDS
    if not within_session(n, sess):
        if debug: print("[LIVE] outside session", sess, n.strftime("%H:%M"))
        return
    if news_guard(n, cmn["news_manual_csv"], cmn["news_window_min"]):
        if debug: print("[LIVE] blocked news")
        return
    if spread_guard(mt, cmn["symbol"], cmn["max_spread_pts"], dynamic=orb.get("dynamic_spread_pts"), now=n):
        if debug: print("[LIVE] blocked spread")
        return
    if cmn.get("rollover_lock") and rollover_guard(n, cmn["rollover_range_local"]):
        if debug: print("[LIVE] blocked rollover")
        return

    # nếu đã có position -> quản trị (hủy pending đối ứng, trailing)
    pos = mt.find_open_position(cmn["symbol"], magic=MAGIC)
    if pos:
        # nếu có position và chưa ghi risk_usd cho ticket -> ghi
        if str(pos.ticket) not in STATE.get("open_risk_usd", {}):
            # ước tính sl_dist theo SL hiện tại
            if pos.sl and pos.sl > 0:
                sl_dist = (pos.price_open - pos.sl) if pos.type==0 else (pos.sl - pos.price_open)
                risk_usd = risk_usd_from(pos.volume, sl_dist)
            else:
                # fallback: dùng planned nếu chưa có SL (không nên xảy ra)
                risk_usd = STATE.get("open_risk_usd", {}).get("planned", 0.0)
            STATE.setdefault("open_risk_usd", {})[str(pos.ticket)] = float(abs(risk_usd))
            save_state(STATE)
        # huỷ tất cả pending còn lại của magic này
        mt.cancel_pendings(symbol=cmn["symbol"], magic=MAGIC)
        # trailing
        df = mt.ohlc(cmn["symbol"], orb["timeframe"], bars=200)
        atr = (df["high"]-df["low"]).rolling(orb["atr_period"]).mean().iloc[-1]
        last = df["close"].iloc[-1]
        desired_sl = trail_to(last, "BUY" if pos.type==0 else "SELL", atr, orb["trail_atr_mult"])
        # chỉ dời SL theo hướng giảm rủi ro
        if pos.type==0:  # BUY
            if desired_sl > 0 and (pos.sl == 0 or desired_sl > pos.sl):
                mt.modify_position_sl(pos.ticket, desired_sl)
        else:            # SELL
            if desired_sl > 0 and (pos.sl == 0 or desired_sl < pos.sl):
                mt.modify_position_sl(pos.ticket, desired_sl)
        return

    # nếu chưa có position -> đặt 2 pending theo tín hiệu
    df = mt.ohlc(cmn["symbol"], orb["timeframe"], bars=1500)
    sig = build_orb_signal(df, orb)
    if not sig:
        if debug: print("[LIVE] no signal")
        return
    atr = sig["atr"]
    place_both(sig, atr)

    # đóng/huỷ cuối phiên
    cancel_at = datetime.combine(n.date(), dtime.fromisoformat(orb["cancel_pendings_at"])).replace(tzinfo=tz)
    flat_at   = datetime.combine(n.date(), dtime.fromisoformat(orb["flat_all_at"])).replace(tzinfo=tz)
    if n >= cancel_at:
        mt.cancel_pendings(symbol=cmn["symbol"], magic=MAGIC)
    if n >= flat_at:
        p = mt.find_open_position(cmn["symbol"], magic=MAGIC)
        if p: 
            mt.close_position(p.ticket)
            # Gửi thông báo tổng kết cuối ngày sau khi đóng position
            time.sleep(2)  # Đợi deal được ghi
            send_daily_summary()

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["once","loop"], default="loop")
    ap.add_argument("--interval", type=int, default=30)
    args = ap.parse_args()
    if tg:
        # Send session started notification
        tg.send_session_status(
            status="STARTED",
            reason=f"Trading session begins for {cmn['symbol']} with 0.01 lot"
        )
        # Also send simple startup message
        tg.send_html(f"🚀 <b>eurusd-bot</b> · LIVE started · {cmn['symbol']} · 0.01 lot", key="boot", force=True)
    if args.mode == "once":
        main_once(debug=True)
    else:
        while True:
            try:
                main_once(debug=True)
            except Exception as e:
                print("[LIVE ERROR]", e)
                if tg: 
                    # Send error alert
                    tg.send_error_alert(
                        error_type="Live Trading Error",
                        error_message=str(e)[:100],
                        context="Main trading loop"
                    )
                    # Also send simple error message
                    tg.send_html(f"❗ <b>eurusd-bot</b> · Error: <code>{str(e)[:50]}...</code>", key="err")
            time.sleep(args.interval)
