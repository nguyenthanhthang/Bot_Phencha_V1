import time
import threading
from datetime import datetime, timedelta
import pytz
from typing import Dict, Set, Optional
from core.notifier import TelegramNotifier
from core.mt5_adapter import MT5

class TradeMonitor:
    def __init__(self, notifier: TelegramNotifier, timezone: str = "Asia/Ho_Chi_Minh"):
        self.notifier = notifier
        self.tz = pytz.timezone(timezone)
        self.magic_numbers: Set[int] = set()
        self.monitoring = False
        self.monitor_thread: Optional[threading.Thread] = None
        
        # Track positions to detect changes
        self.last_positions: Dict[int, Dict] = {}  # ticket -> position info
        self.last_orders: Dict[int, Dict] = {}     # ticket -> order info
        
        # MT5 adapter
        self.mt = MT5(timezone)
        self.mt.init()

    def add_magic_number(self, magic: int):
        """Thêm magic number để monitor"""
        self.magic_numbers.add(magic)
        print(f"[TRADE_MONITOR] Added magic number: {magic}")

    def remove_magic_number(self, magic: int):
        """Xóa magic number khỏi monitoring"""
        self.magic_numbers.discard(magic)
        print(f"[TRADE_MONITOR] Removed magic number: {magic}")

    def start_monitoring(self, interval: float = 2.0):
        """Bắt đầu monitoring thread"""
        if self.monitoring:
            print("[TRADE_MONITOR] Already monitoring")
            return
            
        self.monitoring = True
        self.monitor_thread = threading.Thread(
            target=self._monitor_loop, 
            args=(interval,), 
            daemon=True
        )
        self.monitor_thread.start()
        print(f"[TRADE_MONITOR] Started monitoring with {interval}s interval")

    def stop_monitoring(self):
        """Dừng monitoring thread"""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        print("[TRADE_MONITOR] Stopped monitoring")

    def _monitor_loop(self, interval: float):
        """Main monitoring loop"""
        while self.monitoring:
            try:
                self._check_position_changes()
                self._check_order_changes()
                time.sleep(interval)
            except Exception as e:
                print(f"[TRADE_MONITOR ERROR] {e}")
                time.sleep(interval)

    def _check_position_changes(self):
        """Kiểm tra thay đổi positions"""
        try:
            # Lấy tất cả positions hiện tại
            current_positions = self.mt.list_positions(tz=self.tz.zone)
            
            # Lọc theo magic numbers
            filtered_positions = {}
            for pos in current_positions:
                if pos.get("magic") in self.magic_numbers:
                    filtered_positions[pos["ticket"]] = pos
            
            # So sánh với positions trước đó
            current_tickets = set(filtered_positions.keys())
            last_tickets = set(self.last_positions.keys())
            
            # Positions mới (được mở)
            new_tickets = current_tickets - last_tickets
            for ticket in new_tickets:
                pos = filtered_positions[ticket]
                self._notify_position_opened(pos)
            
            # Positions đã đóng
            closed_tickets = last_tickets - current_tickets
            for ticket in closed_tickets:
                pos = self.last_positions[ticket]
                self._notify_position_closed(pos)
            
            # Cập nhật last_positions
            self.last_positions = filtered_positions
            
        except Exception as e:
            print(f"[TRADE_MONITOR] Error checking positions: {e}")

    def _check_order_changes(self):
        """Kiểm tra thay đổi orders (pending orders)"""
        try:
            # Lấy tất cả pending orders hiện tại
            current_orders = self.mt.list_pendings(tz=self.tz.zone)
            
            # Lọc theo magic numbers
            filtered_orders = {}
            for order in current_orders:
                if order.get("magic") in self.magic_numbers:
                    filtered_orders[order["ticket"]] = order
            
            # So sánh với orders trước đó
            current_tickets = set(filtered_orders.keys())
            last_tickets = set(self.last_orders.keys())
            
            # Orders mới (được đặt)
            new_tickets = current_tickets - last_tickets
            for ticket in new_tickets:
                order = filtered_orders[ticket]
                self._notify_order_placed(order)
            
            # Orders đã bị hủy/thực thi
            closed_tickets = last_tickets - current_tickets
            for ticket in closed_tickets:
                order = self.last_orders[ticket]
                self._notify_order_cancelled(order)
            
            # Cập nhật last_orders
            self.last_orders = filtered_orders
            
        except Exception as e:
            print(f"[TRADE_MONITOR] Error checking orders: {e}")

    def _notify_position_opened(self, position: Dict):
        """Thông báo position được mở"""
        try:
            self.notifier.send_trade_opened_simple(
                symbol=position["symbol"],
                direction=position["type"],
                volume=position["volume"],
                entry_price=position["price"],
                ticket=position["ticket"],
                magic=position["magic"]
            )
            print(f"[TRADE_MONITOR] Position opened: {position['ticket']}")
        except Exception as e:
            print(f"[TRADE_MONITOR] Error notifying position opened: {e}")

    def _notify_position_closed(self, position: Dict):
        """Thông báo position được đóng"""
        try:
            # Tính duration
            open_time = position.get("time", datetime.now(self.tz))
            if isinstance(open_time, str):
                open_time = datetime.fromisoformat(open_time.replace('Z', '+00:00'))
            duration = datetime.now(self.tz) - open_time
            duration_str = self._format_duration(duration)
            
            # Lấy profit từ position (nếu có)
            profit = position.get("profit", 0.0)
            
            self.notifier.send_trade_closed_simple(
                symbol=position["symbol"],
                direction=position["type"],
                volume=position["volume"],
                entry_price=position["price"],
                exit_price=position["price"],  # Không có exit price trong position data
                profit=profit,
                ticket=position["ticket"],
                duration=duration_str
            )
            print(f"[TRADE_MONITOR] Position closed: {position['ticket']}, Profit: ${profit:.2f}")
        except Exception as e:
            print(f"[TRADE_MONITOR] Error notifying position closed: {e}")

    def _notify_order_placed(self, order: Dict):
        """Thông báo order được đặt"""
        try:
            # Chỉ thông báo cho stop orders (BUY_STOP, SELL_STOP)
            order_type = order["type"]
            if "STOP" in order_type:
                direction = "BUY" if "BUY" in order_type else "SELL"
                self.notifier.send_trade_signal(
                    signal_type="ORDER PLACED",
                    symbol=order["symbol"],
                    price=order["price"],
                    direction=direction,
                    volume=order["volume"],
                    sl=order.get("sl", 0.0),
                    tp=order.get("tp", 0.0),
                    risk_usd=0.0,  # Sẽ tính sau
                    reason=f"Pending {order_type}"
                )
                print(f"[TRADE_MONITOR] Order placed: {order['ticket']} - {order_type}")
        except Exception as e:
            print(f"[TRADE_MONITOR] Error notifying order placed: {e}")

    def _notify_order_cancelled(self, order: Dict):
        """Thông báo order bị hủy"""
        try:
            # Chỉ log, không gửi thông báo để tránh spam
            print(f"[TRADE_MONITOR] Order cancelled: {order['ticket']} - {order['type']}")
        except Exception as e:
            print(f"[TRADE_MONITOR] Error notifying order cancelled: {e}")

    def _format_duration(self, duration: timedelta) -> str:
        """Format duration thành string dễ đọc"""
        total_seconds = int(duration.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        
        if hours > 0:
            return f"{hours}h {minutes}m {seconds}s"
        elif minutes > 0:
            return f"{minutes}m {seconds}s"
        else:
            return f"{seconds}s"

    def get_current_positions(self) -> Dict[int, Dict]:
        """Lấy positions hiện tại"""
        return self.last_positions.copy()

    def get_current_orders(self) -> Dict[int, Dict]:
        """Lấy orders hiện tại"""
        return self.last_orders.copy()

    def get_stats(self) -> Dict:
        """Lấy thống kê monitoring"""
        return {
            "monitoring": self.monitoring,
            "magic_numbers": list(self.magic_numbers),
            "active_positions": len(self.last_positions),
            "active_orders": len(self.last_orders),
            "last_check": datetime.now(self.tz).isoformat()
        }
