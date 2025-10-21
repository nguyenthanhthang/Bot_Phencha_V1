#!/usr/bin/env python3
"""
Volume Profile Strategy với Scaling In
- Lệnh 1: 0.05 lot market order ngay lập tức
- Lệnh 2: 0.05 lot limit order (nếu có cơ hội)
- Cùng SL 3 giá (30 pip)
"""

import sys
from pathlib import Path
import time
import yaml
from datetime import datetime, timedelta
import pytz

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

from core.mt5_adapter import MT5
from core.notifier import TelegramNotifier
from core.risk import size_from_pct
from core.state import load_state, save_state
from strategies.volume_profile_scaling import build_volume_profile_scaling_signal

# Load configs
def load_yaml(p):
    return yaml.safe_load((ROOT/p).open("r", encoding="utf-8"))

cmn = load_yaml("config/common.yaml")
vp_cfg = load_yaml("config/volume_profile.yaml")

# Initialize components
mt = MT5()
tg = TelegramNotifier() if cmn.get("telegram_enabled", False) else None

# Magic number for this strategy
MAGIC = 202501  # Unique magic for scaling strategy

# State management
STATE = load_state()

def is_trading_hours():
    """Kiểm tra giờ giao dịch (7:00-19:00 VN)"""
    vn_tz = pytz.timezone("Asia/Ho_Chi_Minh")
    now = datetime.now(vn_tz)
    hour = now.hour
    
    start_hour = vp_cfg.get("trade_start_hour", 7)
    end_hour = vp_cfg.get("trade_end_hour", 19)
    
    return start_hour <= hour < end_hour

def risk_usd_from(volume, sl_distance):
    """Tính risk USD từ volume và SL distance"""
    # EURUSD: 1 lot = 100,000 units, 1 pip = $10
    pip_value = 10.0  # $10 per pip per lot
    pip_distance = sl_distance / 0.0001  # Convert to pips
    risk_usd = volume * pip_distance * pip_value
    return risk_usd

def place_scaling_orders(sig):
    """Đặt lệnh scaling theo plan"""
    direction = sig["signal"]
    scaling_plan = sig["scaling_plan"]
    total_risk = sig["total_risk"]
    
    # Lưu risk dự kiến
    STATE.setdefault("open_risk_usd", {})
    STATE["open_risk_usd"]["planned"] = total_risk
    save_state(STATE)
    
    # Hủy pending orders cũ
    mt.cancel_pendings(symbol=cmn["symbol"], magic=MAGIC)
    
    results = []
    
    for entry in scaling_plan:
        entry_type = entry["entry_type"]
        volume = entry["volume"]
        price = entry["price"]
        sl = entry["stop_loss"]
        tp = entry["take_profit"]
        order_id = entry["order_id"]
        
        if entry_type == "market":
            # Market order ngay lập tức
            if direction == "long":
                result = mt.buy(volume, price, sl=sl, tp=tp, magic=MAGIC, comment=f"vp_scale_{order_id}")
            else:
                result = mt.sell(volume, price, sl=sl, tp=tp, magic=MAGIC, comment=f"vp_scale_{order_id}")
            
            if result:
                results.append({
                    "order_id": order_id,
                    "type": "market",
                    "result": result,
                    "volume": volume,
                    "price": price
                })
                print(f"  [SCALING] Market order {order_id}: {direction} {volume} lot at {price:.5f}")
        
        elif entry_type == "limit":
            # Limit order
            if direction == "long":
                result = mt.place_limit_order('buy', volume, price, sl=sl, tp=tp, magic=MAGIC, comment=f"vp_scale_{order_id}")
            else:
                result = mt.place_limit_order('sell', volume, price, sl=sl, tp=tp, magic=MAGIC, comment=f"vp_scale_{order_id}")
            
            if result:
                results.append({
                    "order_id": order_id,
                    "type": "limit",
                    "result": result,
                    "volume": volume,
                    "price": price
                })
                print(f"  [SCALING] Limit order {order_id}: {direction} {volume} lot at {price:.5f}")
    
    # Gửi thông báo Telegram
    if tg and results:
        market_orders = [r for r in results if r["type"] == "market"]
        limit_orders = [r for r in results if r["type"] == "limit"]
        
        # Thông báo market orders
        for order in market_orders:
            tg.send_trade_signal(
                signal_type=f"VOLUME PROFILE SCALING {sig['signal_type'].upper()}",
                symbol=cmn["symbol"],
                price=order["price"],
                direction=direction.upper(),
                volume=order["volume"],
                sl=sig["stop_loss"],
                tp=sig["take_profit"],
                risk_usd=total_risk / len(results),  # Risk per order
                reason=f"HVN {sig['signal_type']}, Trend: {sig['trend_bias']}, Order: {order['order_id']}"
            )
        
        # Thông báo chi tiết scaling plan
        hvn_info = ", ".join([f"{h:.5f}" for h in sig["hvn_levels"][:3]])
        limit_info = f"Limit: {limit_orders[0]['price']:.5f}" if limit_orders else "No limit order"
        
        tg.send_html(
            f"📊 <b>Volume Profile Scaling Signal</b>\n"
            f"└ Type: <b>{sig['signal_type'].upper()}</b>\n"
            f"└ Direction: <b>{direction.upper()}</b>\n"
            f"└ Market Entry: <code>{sig['entry_price']:.5f}</code>\n"
            f"└ {limit_info}\n"
            f"└ SL: <code>{sig['stop_loss']:.5f}</code> (30 pip)\n"
            f"└ TP: <code>{sig['take_profit']:.5f}</code>\n"
            f"└ Total Volume: <b>{sig['total_volume']:.2f}</b> lot\n"
            f"└ Total Risk: <b>${sig['total_risk']:.2f}</b>\n"
            f"└ HVN Levels: <code>{hvn_info}</code>\n"
            f"└ Trend: <b>{sig['trend_bias'].upper()}</b>",
            key="vp_scaling_signal", force=True
        )
    
    return results

def sync_closed_deals():
    """Đồng bộ deals đã đóng"""
    last_deal_id = STATE.get("last_deal_id_scaling", 0)
    deals = mt.get_deals_history(last_deal_id)
    
    if not deals:
        return
    
    total_profit = 0
    for deal in deals:
        if deal.get("magic") == MAGIC:
            profit = deal.get("profit", 0)
            total_profit += profit
            
            # Cập nhật risk tracking
            if "open_risk_usd" in STATE:
                STATE["open_risk_usd"]["realized"] = STATE["open_risk_usd"].get("realized", 0) + profit
            
            print(f"  [DEAL] {deal.get('type', 'Unknown')} {deal.get('volume', 0):.2f} lot: ${profit:.2f}")
    
    if total_profit != 0:
        print(f"  [TOTAL] Realized P&L: ${total_profit:.2f}")
        STATE["last_deal_id_scaling"] = max(deal.get("ticket", 0) for deal in deals)
        save_state(STATE)

def main_once():
    """Chạy một lần kiểm tra tín hiệu"""
    try:
        # Kiểm tra giờ giao dịch
        if not is_trading_hours():
            return
        
        # Kiểm tra spread
        si = mt.symbol_info(cmn["symbol"])
        if not si:
            return
        
        spread = si.ask - si.bid
        max_spread = cmn.get("max_spread", 0.0003)
        if spread > max_spread:
            print(f"  [SKIP] Spread too high: {spread:.5f}")
            return
        
        # Kiểm tra rollover (tránh giao dịch 22:00-23:00 VN)
        vn_tz = pytz.timezone("Asia/Ho_Chi_Minh")
        now = datetime.now(vn_tz)
        if 22 <= now.hour < 23:
            print("  [SKIP] Rollover time")
            return
        
        # Kiểm tra daily risk limit
        daily_stop_R = vp_cfg.get("daily_stop_R", 2.0)
        if "open_risk_usd" in STATE:
            realized = STATE["open_risk_usd"].get("realized", 0)
            if realized <= -daily_stop_R * 100:  # $200 loss = 2R
                print(f"  [SKIP] Daily stop loss reached: ${realized:.2f}")
                return
        
        # Kiểm tra position hiện tại
        existing_pos = mt.find_open_position(cmn["symbol"], MAGIC)
        if existing_pos:
            print(f"  [SKIP] Position already open: {existing_pos.get('type', 'Unknown')}")
            return
        
        # Lấy dữ liệu OHLC
        timeframe = vp_cfg.get("timeframe", "H1")
        bars = mt.get_rates(cmn["symbol"], timeframe, 500)  # Lấy 500 bars để đủ tính EMA200
        
        if not bars or len(bars) < 300:
            print("  [SKIP] Insufficient data")
            return
        
        # Cập nhật account balance
        account_info = mt.account_summary()
        vp_cfg["account_balance"] = account_info.get("equity", 10000)
        
        # Tạo DataFrame
        df = pd.DataFrame(bars)
        df.columns = ['time', 'open', 'high', 'low', 'close', 'tick_volume', 'spread', 'real_volume']
        
        # Merge configs
        full_cfg = {**cmn, **vp_cfg}
        
        # Tạo tín hiệu
        signal = build_volume_profile_scaling_signal(df, full_cfg)
        
        if signal:
            print(f"  [SIGNAL] {signal['signal'].upper()} {signal['signal_type']} at {signal['entry_price']:.5f}")
            print(f"  [SCALING] Total volume: {signal['total_volume']:.2f} lot, Risk: ${signal['total_risk']:.2f}")
            
            # Đặt lệnh scaling
            results = place_scaling_orders(signal)
            
            if results:
                print(f"  [SUCCESS] Placed {len(results)} orders")
            else:
                print("  [FAIL] Failed to place orders")
        else:
            print("  [NO SIGNAL] No Volume Profile scaling signal")
    
    except Exception as e:
        print(f"  [ERROR] {e}")
        if tg:
            tg.send_error(f"Volume Profile Scaling Error: {e}")

def main():
    """Main loop"""
    print("="*60)
    print("VOLUME PROFILE SCALING STRATEGY")
    print("="*60)
    print(f"Symbol: {cmn['symbol']}")
    print(f"Timeframe: {vp_cfg.get('timeframe', 'H1')}")
    print(f"Magic: {MAGIC}")
    print(f"Lot size: 0.05 per order")
    print(f"Max entries: 2")
    print(f"SL distance: 30 pip (3 giá)")
    print("="*60)
    
    while True:
        try:
            # Đồng bộ deals
            sync_closed_deals()
            
            # Chạy strategy
            main_once()
            
            # Chờ 1 phút
            time.sleep(60)
            
        except KeyboardInterrupt:
            print("\n[STOP] Strategy stopped by user")
            break
        except Exception as e:
            print(f"[ERROR] {e}")
            time.sleep(60)

if __name__ == "__main__":
    main()
