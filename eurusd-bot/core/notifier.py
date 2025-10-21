import time, requests
from datetime import datetime
import pytz
from typing import Optional, Dict, Any, List
import threading

class TelegramNotifier:
    def __init__(self, bot_token: str, chat_ids: List[int], cooldown_sec: int = 90, 
                 bot_name: str = "eurusd-bot", label: str = "[EURUSD LIVE]"):
        self.base = f"https://api.telegram.org/bot{bot_token}"
        self.chat_ids = chat_ids
        self.cooldown = cooldown_sec
        self.bot_name = bot_name
        self.label = label
        self._last = {}  # key -> last epoch
        self._session = requests.Session()  # Reuse connections for better performance
        self._lock = threading.Lock()  # Thread safety for cooldown

    def _send(self, payload: dict, key: str = "generic", force: bool = False, chat_id: int = None):
        with self._lock:
            now = time.time()
            if not force and key in self._last and now - self._last[key] < self.cooldown:
                return False
            
            try:
                if chat_id:
                    payload["chat_id"] = chat_id
                    r = self._session.post(f"{self.base}/sendMessage", data=payload, timeout=5)
                    r.raise_for_status()
                    self._last[key] = now
                    return True
                else:
                    # Send to all chat_ids
                    success_count = 0
                    for cid in self.chat_ids:
                        try:
                            payload["chat_id"] = cid
                            r = self._session.post(f"{self.base}/sendMessage", data=payload, timeout=5)
                            r.raise_for_status()
                            success_count += 1
                        except Exception as e:
                            print(f"[TELEGRAM ERROR] Failed to send to chat {cid}: {e}")
                    
                    if success_count > 0:
                        self._last[key] = now
                        return True
                    return False
                    
            except Exception as e:
                print(f"[TELEGRAM ERROR] {e}")
                return False

    def send_message_to_chat(self, message: str, chat_id: int, key: str = "generic", force: bool = False):
        """Gửi tin nhắn đến chat cụ thể"""
        return self._send(
            {"text": message, "disable_web_page_preview": True},
            key, force, chat_id
        )

    def send_text(self, text: str, key: str = "generic", force: bool = False):
        """Gửi tin nhắn text đến tất cả chat_ids"""
        return self._send(
            {"text": text, "disable_web_page_preview": True},
            key, force
        )

    def send_html(self, html: str, key: str = "generic", force: bool = False):
        """Gửi tin nhắn HTML đến tất cả chat_ids"""
        return self._send(
            {"text": html, "parse_mode": "HTML", "disable_web_page_preview": True},
            key, force
        )

    def send_trade_opened_simple(self, symbol: str, direction: str, volume: float, 
                                entry_price: float, ticket: int, magic: int):
        """Gửi thông báo trade đã mở (format đơn giản)"""
        emoji = "✅"
        direction_emoji = "📈" if direction.upper() == "BUY" else "📉"
        
        html = f"""
🤖 <b>{self.bot_name}</b> - TRADE OPENED {emoji}
{direction_emoji} <b>{direction}</b> {symbol}

💰 <b>Entry:</b> {entry_price:.5f}
📊 <b>Volume:</b> {volume:.2f} lots
🎫 <b>Ticket:</b> {ticket}
🔮 <b>Magic:</b> {magic}

⏰ <b>Time:</b> {self._get_vietnam_time()}
        """.strip()
        
        return self.send_html(html, key="trade_opened")

    def send_trade_closed_simple(self, symbol: str, direction: str, volume: float,
                                entry_price: float, exit_price: float, profit: float,
                                ticket: int, duration: str = ""):
        """Gửi thông báo trade đã đóng (format đơn giản)"""
        profit_emoji = "💰" if profit > 0 else "💸"
        profit_sign = "+" if profit > 0 else ""
        
        html = f"""
🤖 <b>{self.bot_name}</b> - TRADE CLOSED {profit_emoji}
{direction_emoji} <b>{direction}</b> {symbol}

💰 <b>Entry:</b> {entry_price:.5f}
💸 <b>Exit:</b> {exit_price:.5f}
📊 <b>Volume:</b> {volume:.2f} lots
🎫 <b>Ticket:</b> {ticket}

💵 <b>Profit:</b> <b>{profit_sign}${profit:.2f}</b>
⏱️ <b>Duration:</b> {duration}
⏰ <b>Time:</b> {self._get_vietnam_time()}
        """.strip()
        
        return self.send_html(html, key="trade_closed")

    def send_trade_signal(self, signal_type: str, symbol: str, price: float, 
                         direction: str, volume: float, sl: float, tp: float, 
                         risk_usd: float, reason: str = ""):
        """Gửi thông báo tín hiệu trade"""
        emoji = "🟢" if direction.upper() == "BUY" else "🔴"
        direction_emoji = "📈" if direction.upper() == "BUY" else "📉"
        
        html = f"""
🤖 <b>{self.bot_name}</b> - {signal_type.upper()} {emoji}
{direction_emoji} <b>{direction}</b> {symbol}

💰 <b>Entry:</b> {price:.5f}
📊 <b>Volume:</b> {volume:.2f} lots
🛡️ <b>SL:</b> {sl:.5f}
🎯 <b>TP:</b> {tp:.5f}
💵 <b>Risk:</b> ${risk_usd:.2f}

📝 <b>Reason:</b> {reason}
⏰ <b>Time:</b> {self._get_vietnam_time()}
        """.strip()
        
        return self.send_html(html, key="trade_signal")

    def send_trade_opened(self, symbol: str, direction: str, volume: float, 
                         entry_price: float, ticket: int, magic: int):
        """Gửi thông báo trade đã mở (format chi tiết)"""
        return self.send_trade_opened_simple(symbol, direction, volume, entry_price, ticket, magic)

    def send_trade_closed(self, symbol: str, direction: str, volume: float,
                         entry_price: float, exit_price: float, profit: float,
                         ticket: int, duration: str = ""):
        """Gửi thông báo trade đã đóng (format chi tiết)"""
        return self.send_trade_closed_simple(symbol, direction, volume, entry_price, exit_price, profit, ticket, duration)

    def send_daily_summary(self, total_trades: int, winning_trades: int, 
                          total_profit: float, win_rate: float, 
                          best_trade: float, worst_trade: float):
        """Gửi báo cáo tổng kết ngày"""
        profit_emoji = "🎉" if total_profit > 0 else "😔"
        profit_sign = "+" if total_profit > 0 else ""
        
        html = f"""
🤖 <b>{self.bot_name}</b> - DAILY SUMMARY
{profit_emoji} <b>{self._get_vietnam_date()}</b>

📊 <b>Statistics:</b>
• Total Trades: {total_trades}
• Winning Trades: {winning_trades}
• Win Rate: {win_rate:.1f}%

💰 <b>Performance:</b>
• Total P&L: <b>{profit_sign}${total_profit:.2f}</b>
• Best Trade: +${best_trade:.2f}
• Worst Trade: {worst_trade:.2f}

⏰ <b>Report Time:</b> {self._get_vietnam_time()}
        """.strip()
        
        return self.send_html(html, key="daily_summary")

    def send_error_alert(self, error_type: str, error_message: str, 
                        context: str = ""):
        """Gửi thông báo lỗi"""
        html = f"""
🚨 <b>{self.bot_name}</b> - ERROR ALERT
❌ <b>{error_type}</b>

📝 <b>Message:</b> {error_message}
🔍 <b>Context:</b> {context}

⏰ <b>Time:</b> {self._get_vietnam_time()}
        """.strip()
        
        return self.send_html(html, key="error_alert", force=True)

    def send_session_status(self, status: str, reason: str = ""):
        """Gửi thông báo trạng thái phiên giao dịch"""
        status_emoji = {
            "STARTED": "🟢",
            "STOPPED": "🔴", 
            "PAUSED": "⏸️",
            "RESUMED": "▶️"
        }.get(status, "ℹ️")
        
        html = f"""
🤖 <b>{self.bot_name}</b> - SESSION {status}
{status_emoji} <b>Trading Session</b>

📝 <b>Reason:</b> {reason}
⏰ <b>Time:</b> {self._get_vietnam_time()}
        """.strip()
        
        return self.send_html(html, key="session_status")

    def send_risk_alert(self, alert_type: str, current_value: float, 
                       limit_value: float, action: str = ""):
        """Gửi thông báo cảnh báo rủi ro"""
        html = f"""
⚠️ <b>{self.bot_name}</b> - RISK ALERT
🚨 <b>{alert_type}</b>

📊 <b>Current:</b> {current_value:.2f}
🚫 <b>Limit:</b> {limit_value:.2f}
🎯 <b>Action:</b> {action}

⏰ <b>Time:</b> {self._get_vietnam_time()}
        """.strip()
        
        return self.send_html(html, key="risk_alert", force=True)

    def send_market_update(self, symbol: str, current_price: float, 
                          spread: float, trend: str = ""):
        """Gửi cập nhật thị trường"""
        trend_emoji = {
            "UP": "📈",
            "DOWN": "📉", 
            "SIDEWAYS": "➡️"
        }.get(trend, "📊")
        
        html = f"""
🤖 <b>{self.bot_name}</b> - MARKET UPDATE
{trend_emoji} <b>{symbol}</b>

💰 <b>Price:</b> {current_price:.5f}
📏 <b>Spread:</b> {spread:.1f} pts
📊 <b>Trend:</b> {trend}

⏰ <b>Time:</b> {self._get_vietnam_time()}
        """.strip()
        
        return self.send_html(html, key="market_update")

    def send_ready_help(self, chat_id: int):
        """Gửi danh sách commands khi bot ready"""
        html = f"""
✅ <b>{self.bot_name}</b> ready {self.label}

<pre>
Commands:
/start         📋 Show this help
/profit        📈 P&L stats
/pendings      ⏳ Orders
/status        📊 Bot status
/open          🟢 Positions
/equity        💼 Account
/flat          🛑 Close all
/cancelpendings 🧹 Cancel orders
</pre>
        """.strip()
        
        return self.send_message_to_chat(html, chat_id, key="help", force=True)

    def _get_vietnam_time(self) -> str:
        """Lấy thời gian Việt Nam hiện tại"""
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        return datetime.now(tz).strftime("%H:%M:%S %d/%m/%Y")

    def _get_vietnam_date(self) -> str:
        """Lấy ngày Việt Nam hiện tại"""
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        return datetime.now(tz).strftime("%d/%m/%Y")