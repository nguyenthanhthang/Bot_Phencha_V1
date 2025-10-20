import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta, timezone
import pytz

class MT5:
    def __init__(self, tz="Asia/Ho_Chi_Minh"):
        self.tz = pytz.timezone(tz)

    def init(self):
        if not mt5.initialize():
            raise SystemExit(f"MT5 init fail: {mt5.last_error()}")

    def symbol_info(self, symbol):
        si = mt5.symbol_info(symbol)
        if not si or not si.visible:
            if not mt5.symbol_select(symbol, True):
                raise SystemExit(f"Symbol not visible: {symbol}")
        return mt5.symbol_info(symbol)

    def tick(self, symbol):
        return mt5.symbol_info_tick(symbol)

    def ohlc(self, symbol, timeframe="M15", bars=1500):
        tf = getattr(mt5, f"TIMEFRAME_{timeframe}")
        rates = mt5.copy_rates_from_pos(symbol, tf, 0, bars)
        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s").dt.tz_localize("UTC").dt.tz_convert(self.tz)
        return df

    def list_positions(self, symbol=None, tz="Asia/Ho_Chi_Minh"):
        pos = mt5.positions_get(symbol=symbol) if symbol else mt5.positions_get()
        if not pos: return []
        rows = []
        z = pytz.timezone(tz)
        for p in pos:
            rows.append({
                "ticket": p.ticket,
                "symbol": p.symbol,
                "type": "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL",
                "volume": p.volume,
                "price": p.price_open,
                "sl": p.sl,
                "tp": p.tp,
                "profit": p.profit,
                "swap": p.swap,
                "time": datetime.fromtimestamp(p.time, pytz.UTC).astimezone(z),
                "comment": p.comment,
                "magic": p.magic,
            })
        return rows

    def list_pendings(self, symbol=None, tz="Asia/Ho_Chi_Minh"):
        od = mt5.orders_get(symbol=symbol) if symbol else mt5.orders_get()
        if not od: return []
        tmap = {
            mt5.ORDER_TYPE_BUY_LIMIT: "BUY_LIMIT",
            mt5.ORDER_TYPE_SELL_LIMIT: "SELL_LIMIT",
            mt5.ORDER_TYPE_BUY_STOP: "BUY_STOP",
            mt5.ORDER_TYPE_SELL_STOP: "SELL_STOP",
            mt5.ORDER_TYPE_BUY_STOP_LIMIT: "BUY_STOP_LIMIT",
            mt5.ORDER_TYPE_SELL_STOP_LIMIT: "SELL_STOP_LIMIT",
        }
        rows = []
        z = pytz.timezone(tz)
        for o in od:
            rows.append({
                "ticket": o.ticket,
                "symbol": o.symbol,
                "type": tmap.get(o.type, str(o.type)),
                "volume": o.volume_current,
                "price": o.price_open,
                "sl": o.sl,
                "tp": o.tp,
                "time": datetime.fromtimestamp(o.time_setup, pytz.UTC).astimezone(z),
                "comment": o.comment,
                "magic": o.magic,
            })
        return rows

    # --- LIVE order helpers ---
    def _stop_limits(self, symbol):
        si = mt5.symbol_info(symbol)
        stop_level_pts  = getattr(si, "stops_level", 0)       # points
        freeze_level_pts= getattr(si, "freeze_level", 0)
        return si, int(stop_level_pts), int(freeze_level_pts)

    def _ensure_visible(self, symbol):
        si = mt5.symbol_info(symbol)
        if not si or not si.visible:
            mt5.symbol_select(symbol, True)
        return mt5.symbol_info(symbol)

    def place_stop(self, symbol, side: str, entry_price: float, lot: float,
                   sl: float|None=None, tp: float|None=None,
                   magic: int=20251019, comment: str="EURUSD_ORB",
                   expiry_min: int|None=None, deviation: int=10):
        """
        side: 'BUY_STOP' | 'SELL_STOP'
        deviation: slippage in points for market ops (not used for pending)
        expiry_min: minutes from now; None = GTC
        """
        self._ensure_visible(symbol)
        si, stop_pts, freeze_pts = self._stop_limits(symbol)
        point = si.point

        # Respect StopLevel: entry must be at least stop_pts away from current price
        tick = mt5.symbol_info_tick(symbol)
        if not tick: return {"ok": False, "retcode": "NO_TICK"}
        if side == "BUY_STOP" and entry_price <= tick.ask + stop_pts*point:
            entry_price = tick.ask + (stop_pts+1)*point
        if side == "SELL_STOP" and entry_price >= tick.bid - stop_pts*point:
            entry_price = tick.bid - (stop_pts+1)*point

        # Build request
        order_type = mt5.ORDER_TYPE_BUY_STOP if side=="BUY_STOP" else mt5.ORDER_TYPE_SELL_STOP
        req = {
            "action": mt5.TRADE_ACTION_PENDING,
            "symbol": symbol,
            "volume": float(lot),
            "type": order_type,
            "price": float(entry_price),
            "sl": float(sl) if sl else 0.0,
            "tp": float(tp) if tp else 0.0,
            "deviation": deviation,
            "magic": magic,
            "comment": comment,
            "type_filling": mt5.ORDER_FILLING_IOC,
            "type_time": mt5.ORDER_TIME_GTC,
        }
        if expiry_min:
            req["type_time"] = mt5.ORDER_TIME_SPECIFIED
            req["expiration"] = int((datetime.now(timezone.utc)+timedelta(minutes=expiry_min)).timestamp())

        res = mt5.order_send(req)
        ok = res and res.retcode == mt5.TRADE_RETCODE_DONE
        return {"ok": ok, "retcode": getattr(res, 'retcode', None), "order": getattr(res,'order',None), "request": req}

    def modify_position_sl(self, ticket: int, sl_price: float):
        pos = next((p for p in (mt5.positions_get() or []) if p.ticket==ticket), None)
        if not pos: return {"ok": False, "retcode": "NO_POS"}
        req = {
            "action": mt5.TRADE_ACTION_SLTP,
            "position": ticket,
            "sl": float(sl_price),
            "tp": pos.tp,
        }
        res = mt5.order_send(req)
        return {"ok": res and res.retcode == mt5.TRADE_RETCODE_DONE, "retcode": getattr(res, 'retcode', None)}

    def close_position(self, ticket: int, deviation: int=10):
        pos = next((p for p in (mt5.positions_get() or []) if p.ticket==ticket), None)
        if not pos: return {"ok": False, "retcode": "NO_POS"}
        order_type = mt5.ORDER_TYPE_SELL if pos.type==mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY
        res = mt5.order_send({
            "action": mt5.TRADE_ACTION_DEAL,
            "position": pos.ticket,
            "symbol": pos.symbol,
            "volume": pos.volume,
            "type": order_type,
            "price": mt5.symbol_info_tick(pos.symbol).bid if order_type==mt5.ORDER_TYPE_SELL else mt5.symbol_info_tick(pos.symbol).ask,
            "deviation": deviation,
            "magic": pos.magic,
            "comment": "close_by_bot",
            "type_filling": mt5.ORDER_FILLING_IOC,
        })
        return {"ok": res and res.retcode in (mt5.TRADE_RETCODE_DONE, mt5.TRADE_RETCODE_PLACED), "retcode": getattr(res,'retcode',None)}

    def cancel_pendings(self, symbol=None, magic: int|None=None):
        orders = mt5.orders_get(symbol=symbol) or []
        ok_count = 0
        for o in orders:
            if magic is not None and o.magic != magic: 
                continue
            r = mt5.order_send({"action": mt5.TRADE_ACTION_REMOVE, "order": o.ticket})
            if r and r.retcode in (mt5.TRADE_RETCODE_DONE, mt5.TRADE_RETCODE_PLACED): ok_count += 1
        return ok_count

    def find_open_position(self, symbol, magic: int|None=None):
        poss = mt5.positions_get(symbol=symbol) or []
        for p in poss:
            if magic is None or p.magic == magic:
                return p
        return None

    def account_summary(self):
        ai = mt5.account_info()
        if not ai: return {}
        return {
            "balance": float(ai.balance), "equity": float(ai.equity),
            "margin": float(ai.margin), "free_margin": float(ai.margin_free)
        }

    def close_all_positions(self, symbol=None, magic: int|None=None):
        poss = mt5.positions_get(symbol=symbol) or []
        n = 0
        for p in poss:
            if magic is not None and p.magic != magic: 
                continue
            self.close_position(p.ticket)
            n += 1
        return n
