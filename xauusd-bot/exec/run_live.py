import yaml, time
from datetime import datetime
from core.datafeeds import init_mt5, ohlc, m1_last_ndays
from core.profile import volume_profile
from core.levels import swings, pdh_pdl, weekly_hl, confluence
import MetaTrader5 as mt5, pytz

cmn = yaml.safe_load(open("config/common.yaml", encoding="utf-8"))
cfg = yaml.safe_load(open("config/sr_profile.yaml", encoding="utf-8"))
SYMBOL = cmn["symbol"]; TZ = pytz.timezone(cmn["timezone"])

def atr_pts_m5():
    df = ohlc(SYMBOL,"M5",bars=300,tz=cmn["timezone"])
    tr = (df["high"]-df["low"]).rolling(14).mean().iloc[-1]
    return float(tr*100)  # $ -> pts (0.01)

def spread_ok():
    si = mt5.symbol_info(SYMBOL); tick = mt5.symbol_info_tick(SYMBOL)
    if not (si and tick): return False
    spread_pts = int(round((tick.ask - tick.bid)/si.point))
    return spread_pts <= cmn["max_spread_pts"]

def within_sessions():
    now = datetime.now(TZ).strftime("%H:%M")
    L = cmn["sessions"]["london"]; N = cmn["sessions"]["ny"]
    return (L[0] <= now <= L[1]) or (N[0] <= now <= N[1])

def size_from_risk(sl_dist_price, risk_pct=0.30):
    si = mt5.symbol_info(SYMBOL)
    ticks = abs(sl_dist_price) / si.trade_tick_size
    loss_per_lot = ticks * si.trade_tick_value
    equity = mt5.account_info().equity
    max_loss = equity * (risk_pct/100.0)
    lot = max_loss / max(loss_per_lot, 1e-9)
    step, vmin, vmax = si.volume_step, si.volume_min, si.volume_max
    lot = max(vmin, min(vmax, round(lot/step)*step))
    return round(lot, 2)

def place_limit(price, sl):
    req = {
        "action": mt5.TRADE_ACTION_PENDING,
        "symbol": SYMBOL,
        "volume": size_from_risk(sl_dist_price=(price-sl)),
        "type": mt5.ORDER_TYPE_BUY_LIMIT if price<mt5.symbol_info_tick(SYMBOL).bid else mt5.ORDER_TYPE_SELL_LIMIT,
        "price": price,
        "sl": sl,
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_FOK,
        "deviation": 50,
        "magic": 271100,
        "comment": "xau_live_leg1"
    }
    r = mt5.order_send(req)
    print("place:", r.retcode, mt5.last_error())

def main_loop(interval=30):
    init_mt5()
    while True:
        if not within_sessions() or not spread_ok():
            time.sleep(interval); continue

        # Profile & zones
        prof = volume_profile(m1_last_ndays(SYMBOL, cfg["profile"]["days_back"], cmn["timezone"]),
                              cfg["profile"]["bins"], cfg["profile"]["value_area"],
                              cfg["profile"]["lvn_threshold_pct"], cfg["profile"]["hvn_threshold_pct"])
        df_h1 = ohlc(SYMBOL,"H1",2000,cmn["timezone"]); df_h4 = ohlc(SYMBOL,"H4",2000,cmn["timezone"]); df_d1 = ohlc(SYMBOL,"D1",600,cmn["timezone"])
        hi1, lo1 = swings(df_h1, cfg["swings"]["pivot_k"], cfg["swings"]["min_body_mult"])
        hi4, lo4 = swings(df_h4, cfg["swings"]["pivot_k"], cfg["swings"]["min_body_mult"])
        pdh, pdl = pdh_pdl(df_d1); wh, wl = weekly_hl(df_h4)
        sr = sorted(set(hi1+lo1+hi4+lo4+[pdh,pdl,wh,wl]))

        zones = confluence(sr, prof, cfg["confluence"]["max_distance_pts"]/100.0)
        if not zones:
            time.sleep(interval); continue
        z = min(zones, key=lambda x: abs(x["price"]-prof["poc"]))  # chọn 1 zone gần POC

        # ATR-adaptive entry/SL
        atr_pts = atr_pts_m5()
        off_mult,min_off,max_off = cfg["execution"]["entry_offset_from_atr"]
        sl_mult,min_sl,max_sl = cfg["execution"]["sl_from_atr"]
        entry_offset = max(min_off, min(max_off, off_mult*atr_pts))
        sl_buffer    = max(min_sl,  min(max_sl,  sl_mult*atr_pts))

        side_buy = z["price"] < prof["poc"]
        entry = round(z["price"] + (entry_offset/100.0)*(1 if side_buy else -1), 2)
        sl    = round(z["price"] - (sl_buffer/100.0)    *(1 if side_buy else -1), 2)

        # Nếu chưa có pending của bot -> đặt leg1
        my_orders = [o for o in (mt5.orders_get(symbol=SYMBOL) or []) if o.magic==271100]
        if not my_orders:
            place_limit(entry, sl)

        time.sleep(interval)

if __name__=="__main__":
    main_loop(30)
