from datetime import datetime
import numpy as np
import pandas as pd
import MetaTrader5 as mt5
from .base import Strategy, Plan, PlanLeg
from core.datafeeds import ohlc
from core.profile import volume_profile
from core.levels import swings, pdh_pdl, weekly_hl, confluence


class SRProfile(Strategy):
    name = "sr_profile"

    def __init__(self, cfg: dict, deps: dict):
        super().__init__(cfg, deps)
        self.symbol = deps.get('symbol', 'XAUUSDm')
        self.max_positions = cfg.get('max_positions', 3)
        self.base_stop_distance = cfg.get('base_stop_distance', 300)  # points
        self.volume_threshold = cfg.get('volume_threshold', 2.0)
        self.risk_per_trade = cfg.get('risk_per_trade', 0.35)  # %
        self.magic = cfg.get('magic', 271100)
        self._last_signal_time = 0

    def determine_bias(self, df_daily, df_h4, df_h1):
        """Xác định xu hướng chính (long/short/neutral) dựa trên D1, H4, H1."""
        try:
            if df_daily.empty or df_h4.empty or df_h1.empty:
                return 'NEUTRAL'
            
            # Simple trend detection using EMA200 on D1 and price position
            d1_close = df_daily['close'].iloc[-1]
            d1_ema200 = df_daily['close'].ewm(span=200).mean().iloc[-1]
            d1_ema50 = df_daily['close'].ewm(span=50).mean().iloc[-1]
            
            h4_close = df_h4['close'].iloc[-1]
            h4_ema50 = df_h4['close'].ewm(span=50).mean().iloc[-1]
            
            # Check for uptrend
            trend_up = (d1_close > d1_ema200 and d1_close > d1_ema50) or (h4_close > h4_ema50)
            # Check for downtrend  
            trend_down = (d1_close < d1_ema200 and d1_close < d1_ema50) or (h4_close < h4_ema50)
            
            if trend_up and not trend_down:
                return 'LONG'
            elif trend_down and not trend_up:
                return 'SHORT'
            else:
                return 'NEUTRAL'
        except Exception:
            return 'NEUTRAL'

    def get_volume_profile_levels(self, df, bins=10):
        """Tính toán các mức giá quan trọng dựa trên Volume Profile (tick volume)."""
        try:
            if df.empty or 'tick_volume' not in df.columns:
                return []
            
            # Chia khoảng giá trong df thành 'bins' khoảng, tính tổng tick_volume mỗi khoảng
            price_range = pd.qcut(df['close'], q=bins, duplicates='drop')
            volume_clusters = df.groupby(price_range, observed=True)['tick_volume'].sum()
            
            if volume_clusters.empty:
                return []
            
            # Ngưỡng xác định mức volume cao bất thường
            vol_threshold = volume_clusters.mean() + volume_clusters.std()
            high_vol_clusters = volume_clusters[volume_clusters > vol_threshold]
            
            # Trả về danh sách các mức giá đại diện (giữa khoảng) cho các cụm volume cao
            levels = []
            for interval in high_vol_clusters.index:
                if hasattr(interval, 'mid'):  # interval like (price1, price2]
                    levels.append(interval.mid)  # trung điểm khoảng
                else:
                    # nếu không có .mid, lấy trung bình
                    levels.append((interval.left + interval.right) / 2)
            return sorted(levels)
        except Exception:
            return []

    def generate_signals(self, data):
        """
        Phân tích dữ liệu và tạo tín hiệu giao dịch.
        `data` giả sử là dict chứa DataFrame cho các khung thời gian:
         data = {'D1': df_daily, 'H4': df_h4, 'H1': df_h1, 'M15': df_m15, 'M5': df_m5}
        """
        try:
            df_d = data['D1']; df_h4 = data['H4']; df_h1 = data['H1']
            df_m15 = data['M15']; df_m5 = data['M5']
            current_price = df_m5['close'].iloc[-1]
            bias = self.determine_bias(df_d, df_h4, df_h1)
            if bias == 'NEUTRAL':
                return None  # không có xu hướng rõ, không giao dịch
            
            # Xác định mức Volume Profile trên H1 (hoặc H4) làm hỗ trợ/kháng cự
            vol_levels = self.get_volume_profile_levels(df_h1, bins=10)
            # Tách thành hỗ trợ (dưới giá) và kháng cự (trên giá)
            support_levels = [lvl for lvl in vol_levels if lvl < current_price]
            resistance_levels = [lvl for lvl in vol_levels if lvl > current_price]
            nearest_support = max(support_levels) if support_levels else None
            nearest_resistance = min(resistance_levels) if resistance_levels else None
            
            signal = None
            # Kiểm tra tín hiệu breakout (theo bias)
            if bias == 'LONG' and nearest_resistance:
                # Điều kiện: giá vượt kháng cự gần nhất + volume spike trên M15
                level = nearest_resistance
                last_m15_close = df_m15['close'].iloc[-1]
                prev_m15_close = df_m15['close'].iloc[-2]
                # volume gần nhất so với trung bình 20 phiên
                vol_ratio = df_m15['tick_volume'].iloc[-1] / (df_m15['tick_volume'].rolling(20).mean().iloc[-1] + 1e-6)
                if last_m15_close > level and prev_m15_close <= level and vol_ratio > self.volume_threshold:
                    signal = {'action': 'BUY', 'type': 'breakout', 'price': last_m15_close, 'level': level}
            
            if bias == 'LONG' and nearest_support and signal is None:
                # Kiểm tra tín hiệu phản ứng (fade) tại hỗ trợ gần nhất
                level = nearest_support
                last_m5_close = df_m5['close'].iloc[-1]
                last_m5_low = df_m5['low'].iloc[-1]
                prev_m5_close = df_m5['close'].iloc[-2]
                # Điều kiện: giá chạm hỗ trợ (ví dụ low xuyên nhẹ dưới level) rồi đóng trên level, xuất hiện nến đảo chiều
                if last_m5_close > level and last_m5_low < level:
                    # Kiểm tra mô hình nến đảo chiều đơn giản: nến trước giảm, nến hiện tại tăng
                    if prev_m5_close < df_m5['open'].iloc[-2] and last_m5_close > df_m5['open'].iloc[-1]:
                        signal = {'action': 'BUY', 'type': 'rebound', 'price': last_m5_close, 'level': level}
            
            # (Có thể bổ sung logic Short tương tự cho bias == 'SHORT')
            return signal
        except Exception:
            return None

    def plan(self, now: datetime):
        """Tạo kế hoạch giao dịch (paper mode)."""
        try:
            # Load data for analysis with error handling
            data = {}
            timeframes = ['D1', 'H4', 'H1', 'M15', 'M5']
            bars_count = {'D1': 100, 'H4': 200, 'H1': 200, 'M15': 100, 'M5': 50}
            
            for tf in timeframes:
                try:
                    data[tf] = ohlc(self.symbol, tf, bars_count[tf], "Asia/Ho_Chi_Minh")
                except Exception:
                    data[tf] = pd.DataFrame()  # Empty DataFrame as fallback
            
            # Check if we have minimum required data
            if data['M5'].empty or data['H1'].empty:
                return None  # Skip if critical timeframes are missing
            
            signal = self.generate_signals(data)
            if not signal:
                return None
            
            # Create plan
            entry_price = signal['price']
            sl_price = self.calculate_stop_loss(signal)
            
            plan = Plan(
                symbol=self.symbol,
                side=signal['action'].lower(),
                legs=[PlanLeg(type="LIMIT", price=entry_price, risk_pct=self.risk_per_trade)],
                shared_sl=sl_price,
                tp={"tp1_R": 1.2, "partial": 0.5, "tp2_R": 3.0},
                meta={"type": signal['type'], "level": signal['level']}
            )
            
            return plan
        except Exception:
            return None

    def calculate_stop_loss(self, signal):
        """Tính stop loss dựa trên loại tín hiệu và khoảng cách cơ bản."""
        entry_price = signal['price']
        if signal['type'] == 'breakout':
            if signal['action'] == 'BUY':
                return entry_price - self.base_stop_distance * 0.1  # 0.1 nếu 1 point = 0.1$
            else:
                return entry_price + self.base_stop_distance * 0.1
        elif signal['type'] == 'rebound':
            level = signal['level']
            if signal['action'] == 'BUY':
                return level - (self.base_stop_distance * 0.1)
            else:
                return level + (self.base_stop_distance * 0.1)
        return entry_price - self.base_stop_distance * 0.1

    def execute(self, now: datetime):
        """Thực thi lệnh giao dịch (live mode)."""
        try:
            # First manage existing positions
            self.manage_positions()
            
            # Check if we already have max positions
            existing_orders = mt5.orders_get(symbol=self.symbol) or []
            my_orders = [o for o in existing_orders if o.magic == self.magic]
            
            if len(my_orders) >= self.max_positions:
                return
            
            # Generate signal with error handling for each timeframe
            data = {}
            timeframes = ['D1', 'H4', 'H1', 'M15', 'M5']
            bars_count = {'D1': 100, 'H4': 200, 'H1': 200, 'M15': 100, 'M5': 50}
            
            for tf in timeframes:
                try:
                    data[tf] = ohlc(self.symbol, tf, bars_count[tf], "Asia/Ho_Chi_Minh")
                except Exception as e:
                    # Log specific timeframe error but continue
                    if 'notify' in self.deps:
                        self.deps['notify'].send_error_notification(f"Failed to load {tf} data: {str(e)}", f"SRProfile data load: {self.symbol}")
                    data[tf] = pd.DataFrame()  # Empty DataFrame as fallback
            
            # Check if we have minimum required data
            if data['M5'].empty or data['H1'].empty:
                return  # Skip if critical timeframes are missing
            
            signal = self.generate_signals(data)
            if not signal:
                return
            
            # Execute trade
            result = self.execute_trade(signal)
            if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                # Send notification
                if 'notify' in self.deps:
                    self.deps['notify'].send_trade_signal(
                        signal_type=signal['type'],
                        symbol=self.symbol,
                        price=signal['price'],
                        direction=signal['action'],
                        volume=result.request.volume,
                        sl=self.calculate_stop_loss(signal),
                        tp=signal['price'] + (signal['price'] - self.calculate_stop_loss(signal)) * 2,
                        risk_usd=mt5.account_info().equity * (self.risk_per_trade / 100.0),
                        reason=f"Level: {signal['level']:.2f}"
                    )
            
        except Exception as e:
            if 'notify' in self.deps:
                self.deps['notify'].send_error_notification(str(e), f"SRProfile execute: {self.symbol}")

    def place_order(self, signal):
        """Đặt lệnh giao dịch."""
        try:
            entry_price = signal['price']
            sl_price = self.calculate_stop_loss(signal)
            
            # Calculate position size
            si = mt5.symbol_info(self.symbol)
            if not si:
                return
            
            # Simple position sizing based on risk
            equity = mt5.account_info().equity
            risk_amount = equity * (self.risk_per_trade / 100.0)
            stop_distance = abs(entry_price - sl_price)
            tick_value = si.trade_tick_value
            volume = risk_amount / (stop_distance * tick_value)
            
            # Normalize volume
            volume = max(si.volume_min, min(si.volume_max, round(volume / si.volume_step) * si.volume_step))
            
            # Determine order type
            tick = mt5.symbol_info_tick(self.symbol)
            if not tick:
                return
            
            if signal['action'] == 'BUY':
                order_type = mt5.ORDER_TYPE_BUY_LIMIT if entry_price < tick.bid else mt5.ORDER_TYPE_BUY_STOP
            else:
                order_type = mt5.ORDER_TYPE_SELL_LIMIT if entry_price > tick.ask else mt5.ORDER_TYPE_SELL_STOP
            
            # Place order
            request = {
                "action": mt5.TRADE_ACTION_PENDING,
                "symbol": self.symbol,
                "volume": volume,
                "type": order_type,
                "price": entry_price,
                "sl": sl_price,
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_FOK,
                "deviation": 50,
                "magic": self.magic,
                "comment": f"sr_profile_{signal['type']}"
            }
            
            result = mt5.order_send(request)
            if result.retcode == mt5.TRADE_RETCODE_DONE:
                # Send notification
                if 'notify' in self.deps:
                    self.deps['notify'].send_trade_signal(
                        signal_type=signal['type'],
                        symbol=self.symbol,
                        price=entry_price,
                        direction=signal['action'],
                        volume=volume,
                        sl=sl_price,
                        tp=entry_price + (entry_price - sl_price) * 2,  # 2R TP
                        risk_usd=risk_amount,
                        reason=f"Level: {signal['level']:.2f}"
                    )
            
        except Exception as e:
            if 'notify' in self.deps:
                self.deps['notify'].send_error_notification(str(e), f"SRProfile place_order: {self.symbol}")

    def execute_trade(self, signal):
        """Thực thi lệnh dựa trên tín hiệu."""
        if not signal:
            return None
        action = signal['action']  # 'BUY' / 'SELL'
        entry_price = signal['price']
        sl_price = self.calculate_stop_loss(signal)
        
        # Khối lượng vào lệnh tùy theo quản lý vốn
        si = mt5.symbol_info(self.symbol)
        if not si:
            return None
        
        equity = mt5.account_info().equity
        risk_amount = equity * (self.risk_per_trade / 100.0)
        stop_distance = abs(entry_price - sl_price)
        tick_value = si.trade_tick_value
        volume = risk_amount / (stop_distance * tick_value)
        volume = max(si.volume_min, min(si.volume_max, round(volume / si.volume_step) * si.volume_step))
        
        # Place order
        tick = mt5.symbol_info_tick(self.symbol)
        if not tick:
            return None
        
        if action == 'BUY':
            order_type = mt5.ORDER_TYPE_BUY_LIMIT if entry_price < tick.bid else mt5.ORDER_TYPE_BUY_STOP
        else:
            order_type = mt5.ORDER_TYPE_SELL_LIMIT if entry_price > tick.ask else mt5.ORDER_TYPE_SELL_STOP
        
        request = {
            "action": mt5.TRADE_ACTION_PENDING,
            "symbol": self.symbol,
            "volume": volume,
            "type": order_type,
            "price": entry_price,
            "sl": sl_price,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_FOK,
            "deviation": 50,
            "magic": self.magic,
            "comment": "sr_profile"
        }
        
        result = mt5.order_send(request)
        return result

    def manage_positions(self):
        """Quản lý các vị thế mở: DCA thêm lệnh, dời SL."""
        try:
            # Get open positions for this strategy
            positions = mt5.positions_get(symbol=self.symbol) or []
            my_positions = [p for p in positions if p.magic == self.magic]
            
            if not my_positions:
                return
            
            # Nếu có vị thế mở và chưa đủ 3 lệnh, xem xét điều kiện vào thêm (DCA)
            if len(my_positions) < self.max_positions:
                pos = my_positions[0]
                # Ví dụ: nếu giá hiện tại giảm thêm 100 pip so với giá vào cuối cùng và chưa chạm SL => vào thêm
                last_entry_price = my_positions[-1].price_open
                current_price = mt5.symbol_info_tick(self.symbol).bid
                
                if pos.type == mt5.POSITION_TYPE_BUY and current_price < last_entry_price * 0.995:  # giảm ~0.5%
                    # vào thêm 1 lệnh Buy khối lượng tương đương, SL trùng SL ban đầu
                    self.execute_trade({'action': 'BUY', 'type': 'dca', 'price': current_price, 'level': last_entry_price})
            
            # Quản lý dời stop-loss (theo hòa vốn hoặc trailing)
            for pos in my_positions:
                entry = pos.price_open
                sl = pos.sl
                current_price = mt5.symbol_info_tick(self.symbol).bid
                profit_pts = (current_price - entry) * (1 if pos.type == mt5.POSITION_TYPE_BUY else -1)
                
                # Nếu lãi > 300 points và SL chưa dời (vẫn = stop_loss ban đầu) => dời SL lên entry
                if profit_pts > self.base_stop_distance and abs(sl - entry) > 1e-3:
                    new_sl = entry
                    request = {
                        "action": mt5.TRADE_ACTION_SLTP,
                        "symbol": self.symbol,
                        "position": pos.ticket,
                        "sl": new_sl,
                        "tp": pos.tp
                    }
                    mt5.order_send(request)
                    
        except Exception as e:
            if 'notify' in self.deps:
                self.deps['notify'].send_error_notification(str(e), f"SRProfile manage_positions: {self.symbol}")


