"""
Telegram Notifier
Handles notifications with labels and thread organization
"""

import requests
import json
from datetime import datetime
import pytz
import time
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Telegram notification system with thread support"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.telegram_config = config.get('telegram', {})
        self.bot_token = self.telegram_config.get('bot_token')
        # Support both single chat_id and multiple chat_ids
        chat_id = self.telegram_config.get('chat_id')
        chat_ids = self.telegram_config.get('chat_ids', [])
        
        if chat_id and not chat_ids:
            self.chat_ids = [chat_id]  # Convert single chat_id to list
        elif chat_ids:
            self.chat_ids = chat_ids if isinstance(chat_ids, list) else [chat_ids]
        else:
            self.chat_ids = []
            
        self.thread_id = self.telegram_config.get('thread_id')
        self.enabled = self.telegram_config.get('enable_notifications', True)
        self.bot_name = self.telegram_config.get('bot_name', 'xauusd-bot')
        self.cooldown_sec = int(self.telegram_config.get('cooldown_sec', 60))
        self._last_sent_by_label: Dict[str, float] = {}
        self._last: Dict[str, float] = {}
        self._session = requests.Session()
        self.base = f"https://api.telegram.org/bot{self.bot_token}" if self.bot_token else None
        self._connection_errors = 0
        self._last_error_time = 0
        self._temp_disabled_until = 0
        
        if not self.bot_token or not self.chat_ids:
            logger.warning("Telegram bot token or chat IDs not configured")
            self.enabled = False
    
    def send_message(self, message: str, label: str = None, 
                    thread_id: int = None, parse_mode: str = 'HTML', force: bool = False) -> bool:
        """Send message to Telegram"""
        try:
            if not self.enabled:
                logger.debug("Telegram notifications disabled")
                return False
            
            # Check if temporarily disabled due to connection errors
            now = time.time()
            if now < self._temp_disabled_until and not force:
                return False
            
            # Cooldown per label
            if label and not force:
                now_epoch = datetime.now().timestamp()
                last_epoch = self._last_sent_by_label.get(label, 0)
                if now_epoch - last_epoch < self.cooldown_sec:
                    logger.debug(f"Skip sending label '{label}' due to cooldown")
                    return False
                self._last_sent_by_label[label] = now_epoch

            # Prefix with bot name and section label
            header = f"🤖 <b>{self.bot_name}</b>"
            if label:
                header += f" - {label}"
            formatted_message = f"{header}\n{message}"
            
            # Send to all configured chat_ids
            success = False
            for chat_id in self.chat_ids:
                # Prepare request data
                data = {
                    'chat_id': chat_id,
                    'text': formatted_message,
                    'parse_mode': parse_mode,
                    'disable_web_page_preview': True
                }
                
                # Add thread ID if specified
                if thread_id or self.thread_id:
                    data['message_thread_id'] = thread_id or self.thread_id
                
                # Send request
                url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
                response = self._session.post(url, data=data, timeout=10)
            
                if response.status_code == 200:
                    logger.debug(f"Telegram message sent to {chat_id} successfully")
                    success = True
                else:
                    logger.error(f"Telegram API error to {chat_id}: {response.status_code} - {response.text}")
            
            if success:
                # Reset error counter on success
                self._connection_errors = 0
                return True
            else:
                self._handle_connection_error()
                return False
                
        except Exception as e:
            logger.error(f"Error sending Telegram message: {e}")
            self._handle_connection_error()
            return False

    # --- New API compatible with your design ---
    def _send(self, payload: Dict, key: str = "generic", force: bool = False) -> bool:
        try:
            if not self.enabled:
                return False
            if not self.base or not self.chat_ids:
                return False
            now = time.time()
            if not force and key in self._last and now - self._last[key] < self.cooldown_sec:
                return False
            success = False
            for chat_id in self.chat_ids:
                current_payload = dict({"chat_id": chat_id}, **payload)
                r = self._session.post(f"{self.base}/sendMessage", data=current_payload, timeout=10)
                if r.status_code == 200:
                    self._last[key] = now
                    # Reset error counter on success
                    self._connection_errors = 0
                    success = True
                else:
                    logger.error(f"Telegram API error to {chat_id}: {r.status_code} - {r.text}")
            
            if success:
                return True
            else:
                self._handle_connection_error()
                return False
        except Exception as e:
            logger.error(f"Error in _send: {e}")
            self._handle_connection_error()
            return False

    def send_text(self, text: str, key: str = "generic", force: bool = False) -> bool:
        return self._send({"text": text, "disable_web_page_preview": True}, key, force)

    def send_html(self, html: str, key: str = "generic", force: bool = False) -> bool:
        return self._send({"text": html, "parse_mode": "HTML", "disable_web_page_preview": True}, key, force)

    def _handle_connection_error(self):
        """Handle connection errors with exponential backoff"""
        self._connection_errors += 1
        self._last_error_time = time.time()
        
        # Exponential backoff: 1min, 5min, 15min, 30min, then 1hour
        backoff_minutes = [1, 5, 15, 30, 60]
        error_index = min(self._connection_errors - 1, len(backoff_minutes) - 1)
        backoff_seconds = backoff_minutes[error_index] * 60
        
        self._temp_disabled_until = time.time() + backoff_seconds
        
        if self._connection_errors <= 3:  # Only log first few errors
            logger.warning(f"Telegram connection error #{self._connection_errors}. "
                          f"Temporarily disabled for {backoff_minutes[error_index]} minutes.")
        elif self._connection_errors == 4:
            logger.warning("Telegram connection issues persist. Will retry every hour.")

    def _vn_time(self) -> str:
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        return datetime.now(tz).strftime("%H:%M:%S %d/%m/%Y")

    def send_trade_opened_simple(self, symbol: str, direction: str, volume: float, 
                                entry_price: float, ticket: int, magic: int):
        """Gửi thông báo trade đã mở (simplified)"""
        emoji = "📈" if direction.upper() == "BUY" else "📉"
        html = f"""
🤖 <b>{self.bot_name}</b> - TRADE OPENED ✅
{emoji} <b>{direction}</b> {symbol}
💰 <b>Entry:</b> {entry_price:.5f}
📊 <b>Volume:</b> {volume:.2f} lots
🎫 <b>Ticket:</b> {ticket}
🔮 <b>Magic:</b> {magic}
⏰ <b>Time:</b> {self._vn_time()}
""".strip()
        return self.send_html(html, key="trade_opened")

    def send_trade_closed_simple(self, symbol: str, direction: str, volume: float,
                                entry_price: float, exit_price: float, profit: float,
                                ticket: int, duration: str = ""):
        """Gửi thông báo trade đã đóng (simplified)"""
        profit_emoji = "💰" if profit > 0 else "💸"
        profit_sign = "+" if profit > 0 else ""
        direction_emoji = "📈" if direction.upper() == "BUY" else "📉"
        
        html = f"""
🤖 <b>{self.bot_name}</b> - TRADE CLOSED {profit_emoji}
{direction_emoji} <b>{direction}</b> {symbol}
💰 <b>Entry:</b> {entry_price:.5f}
💸 <b>Exit:</b> {exit_price:.5f}
📊 <b>Volume:</b> {volume:.2f} lots
🎫 <b>Ticket:</b> {ticket}
💵 <b>Profit:</b> <b>{profit_sign}${profit:.2f}</b>
⏱️ <b>Duration:</b> {duration}
⏰ <b>Time:</b> {self._vn_time()}
""".strip()
        return self.send_html(html, key="trade_closed")

    def send_message_to_chat(self, message: str, chat_id: int, label: str = None, 
                            thread_id: int = None, parse_mode: str = 'HTML', force: bool = False) -> bool:
        """Send message to specific chat_id only"""
        try:
            if not self.enabled:
                logger.debug("Telegram notifications disabled")
                return False
            
            # Check if temporarily disabled due to connection errors
            now = time.time()
            if now < self._temp_disabled_until and not force:
                return False
            
            # Cooldown per label
            if label and not force:
                now_epoch = datetime.now().timestamp()
                last_epoch = self._last_sent_by_label.get(label, 0)
                if now_epoch - last_epoch < self.cooldown_sec:
                    return False
                self._last_sent_by_label[label] = now_epoch
            
            # Format message with header
            header = f"🤖 <b>{self.bot_name}</b>"
            if label:
                header += f" - {label}"
            formatted_message = f"{header}\n{message}"
            
            # Prepare request data
            data = {
                'chat_id': chat_id,
                'text': formatted_message,
                'parse_mode': parse_mode,
                'disable_web_page_preview': True
            }
            
            # Add thread ID if specified
            if thread_id or self.thread_id:
                data['message_thread_id'] = thread_id or self.thread_id
            
            # Send request
            url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
            response = self._session.post(url, data=data, timeout=10)
            
            if response.status_code == 200:
                logger.debug(f"Telegram message sent to {chat_id} successfully")
                # Reset error counter on success
                self._connection_errors = 0
                return True
            else:
                logger.error(f"Telegram API error to {chat_id}: {response.status_code} - {response.text}")
                self._handle_connection_error()
                return False
                
        except Exception as e:
            logger.error(f"Error sending Telegram message to {chat_id}: {e}")
            self._handle_connection_error()
            return False
    
    def send_trade_notification(self, trade_info: Dict) -> bool:
        """Send trade notification"""
        try:
            if not self.telegram_config.get('notify_on_trade', True):
                return True
            
            trade_id = trade_info.get('trade_id', 'Unknown')
            symbol = trade_info.get('symbol', 'Unknown')
            direction = trade_info.get('direction', 'Unknown')
            entry_price = trade_info.get('entry_price', 0)
            stop_loss = trade_info.get('stop_loss', 0)
            take_profit = trade_info.get('take_profit', 0)
            size = trade_info.get('size', 0)
            confidence = trade_info.get('confidence', 0)
            
            emoji = "🟢" if str(direction).upper() == "BUY" else "🔴"
            message = f"""
{emoji} <b>{str(direction).upper()}</b> {symbol}

💰 <b>Entry:</b> {entry_price:.5f}
📊 <b>Volume:</b> {size}
🛡️ <b>SL:</b> {stop_loss:.5f}
🎯 <b>TP:</b> {take_profit:.5f}
🎯 <b>Confidence:</b> {confidence:.2f}
🆔 <b>Trade ID:</b> {trade_id}
⏰ <b>Time:</b> {self._vn_time()}
            """
            
            return self.send_message(message.strip(), "TRADE", parse_mode='HTML')
        except Exception as e:
            logger.error(f"Error sending trade notification: {e}")
            return False

    # Additional helper messages matching your template
    def send_trade_signal(self, signal_type: str, symbol: str, price: float,
                          direction: str, volume: float, sl: float, tp: float,
                          risk_usd: float, reason: str = "") -> bool:
        emoji = "🟢" if str(direction).upper() == "BUY" else "🔴"
        html = f"""
🤖 <b>{self.bot_name}</b> - {signal_type.upper()}
{emoji} <b>{direction}</b> {symbol}

💰 <b>Entry:</b> {price:.5f}
📊 <b>Volume:</b> {volume:.2f} lots
🛡️ <b>SL:</b> {sl:.5f}
🎯 <b>TP:</b> {tp:.5f}
💵 <b>Risk:</b> ${risk_usd:.2f}

📝 <b>Reason:</b> {reason}
⏰ <b>Time:</b> {self._vn_time()}
        """.strip()
        return self.send_html(html, key="trade_signal")

    def send_trade_opened_simple(self, symbol: str, direction: str, volume: float,
                          entry_price: float, ticket: int, magic: int) -> bool:
        html = f"""
🤖 <b>{self.bot_name}</b> - TRADE OPENED
✅ <b>{direction}</b> {symbol}

💰 <b>Entry:</b> {entry_price:.5f}
📊 <b>Volume:</b> {volume:.2f} lots
🎫 <b>Ticket:</b> {ticket}
🔮 <b>Magic:</b> {magic}

⏰ <b>Time:</b> {self._vn_time()}
        """.strip()
        return self.send_html(html, key="trade_opened")

    def send_trade_closed_simple(self, symbol: str, direction: str, volume: float,
                           entry_price: float, exit_price: float, profit: float,
                           ticket: int, duration: str = "") -> bool:
        profit_emoji = "💰" if profit > 0 else "💸"
        profit_sign = "+" if profit > 0 else ""
        html = f"""
🤖 <b>{self.bot_name}</b> - TRADE CLOSED
{profit_emoji} <b>{direction}</b> {symbol}

💰 <b>Entry:</b> {entry_price:.5f}
💸 <b>Exit:</b> {exit_price:.5f}
📊 <b>Volume:</b> {volume:.2f} lots
🎫 <b>Ticket:</b> {ticket}

💵 <b>Profit:</b> <b>{profit_sign}${profit:.2f}</b>
⏱️ <b>Duration:</b> {duration}
⏰ <b>Time:</b> {self._vn_time()}
        """.strip()
        return self.send_html(html, key="trade_closed")
    
    def send_trade_update(self, trade_id: str, update_type: str, details: Dict) -> bool:
        """Send trade update notification"""
        try:
            if not self.telegram_config.get('notify_on_trade', True):
                return True
            
            emoji_map = {
                'tp1_hit': '🎯',
                'tp2_hit': '🏆',
                'stop_loss': '🛑',
                'closed': '✅',
                'modified': '🔄',
                'error': '❌'
            }
            
            emoji = emoji_map.get(update_type, '📊')
            
            message = f"""
{emoji} <b>TRADE UPDATE</b>

🆔 <b>Trade ID:</b> {trade_id}
📊 <b>Update:</b> {update_type.replace('_', ' ').title()}
⏰ <b>Time:</b> {self._vn_time()}
            """
            
            # Add specific details based on update type
            if update_type == 'tp1_hit':
                message += f"\n💰 <b>Partial Close:</b> {details.get('close_percent', 50)}%"
            elif update_type == 'tp2_hit':
                message += f"\n🏆 <b>Trade Completed:</b> Full profit taken"
            elif update_type == 'stop_loss':
                message += f"\n🛑 <b>Stop Loss Hit:</b> Trade closed at loss"
            elif update_type == 'closed':
                message += f"\n✅ <b>Trade Closed:</b> {details.get('reason', 'Manual close')}"
            elif update_type == 'error':
                message += f"\n❌ <b>Error:</b> {details.get('error', 'Unknown error')}"
            
            return self.send_message(message.strip(), "UPDATE", parse_mode='HTML')
            
        except Exception as e:
            logger.error(f"Error sending trade update: {e}")
            return False
    
    def send_news_alert(self, news_event: Dict) -> bool:
        """Send news alert notification"""
        try:
            if not self.telegram_config.get('notify_on_news', True):
                return True
            
            event = news_event.get('event', 'Unknown Event')
            impact = news_event.get('impact', 'Unknown')
            currency = news_event.get('currency', 'USD')
            datetime_str = news_event.get('datetime', 'Unknown Time')
            
            impact_emoji = {
                'High': '🔴',
                'Medium': '🟡',
                'Low': '🟢'
            }
            
            emoji = impact_emoji.get(impact, '📰')
            
            message = f"""
{emoji} <b>NEWS ALERT</b>

📰 <b>Event:</b> {event}
⚡ <b>Impact:</b> {impact}
💱 <b>Currency:</b> {currency}
⏰ <b>Time:</b> {datetime_str}
            """
            
            return self.send_message(message.strip(), "NEWS", parse_mode='HTML')
            
        except Exception as e:
            logger.error(f"Error sending news alert: {e}")
            return False
    
    def send_error_notification(self, error_message: str, context: str = None) -> bool:
        """Send error notification"""
        try:
            if not self.telegram_config.get('notify_on_errors', True):
                return True
            
            message = f"""
🚨 <b>ERROR ALERT</b>

📝 <b>Message:</b> {error_message}
🔍 <b>Context:</b> {context or 'Unknown'}
⏰ <b>Time:</b> {self._vn_time()}
            """
            
            return self.send_message(message.strip(), "ERROR", parse_mode='HTML', force=True)
            
        except Exception as e:
            logger.error(f"Error sending error notification: {e}")
            return False
    
    def send_daily_summary(self, summary_data: Dict) -> bool:
        """Send daily trading summary"""
        try:
            total_trades = summary_data.get('total_trades', 0)
            winning_trades = summary_data.get('winning_trades', 0)
            losing_trades = summary_data.get('losing_trades', 0)
            total_pnl = summary_data.get('total_pnl', 0)
            win_rate = summary_data.get('win_rate', 0)
            daily_risk = summary_data.get('daily_risk_used', 0)
            
            pnl_emoji = '📈' if total_pnl >= 0 else '📉'
            
            message = f"""
📊 <b>DAILY SUMMARY</b>

📈 <b>Total Trades:</b> {total_trades}
✅ <b>Winning Trades:</b> {winning_trades}
❌ <b>Losing Trades:</b> {losing_trades}
🎯 <b>Win Rate:</b> {win_rate:.1f}%
{pnl_emoji} <b>Total P&L:</b> ${total_pnl:.2f}
⚠️ <b>Daily Risk Used:</b> {daily_risk:.2f}%
⏰ <b>Date:</b> {self._vn_time()}
            """
            
            return self.send_message(message.strip(), "SUMMARY", parse_mode='HTML')
            
        except Exception as e:
            logger.error(f"Error sending daily summary: {e}")
            return False
    
    def send_guard_status(self, guard_status: Dict) -> bool:
        """Send guard status notification"""
        try:
            guards = guard_status.get('guards', {})
            session_info = guard_status.get('session_info', {})
            can_trade = guard_status.get('can_trade', False)
            
            status_emoji = '✅' if can_trade else '❌'
            
            message = f"""
🛡️ <b>GUARD STATUS</b>

{status_emoji} <b>Trading Allowed:</b> {'Yes' if can_trade else 'No'}
📊 <b>Session:</b> {session_info.get('current_session', 'None')}
⏰ <b>Session Active:</b> {'Yes' if session_info.get('is_active') else 'No'}

<b>Guard Results:</b>
• Session Filter: {'✅' if guards.get('session_filter') else '❌'}
• Spread Filter: {'✅' if guards.get('spread_filter') else '❌'}
• News Filter: {'✅' if guards.get('news_filter') else '❌'}
• Rollover Filter: {'✅' if guards.get('rollover_filter') else '❌'}
            """
            
            return self.send_message(message.strip(), "GUARDS", parse_mode='HTML')
            
        except Exception as e:
            logger.error(f"Error sending guard status: {e}")
            return False
    
    def test_connection(self) -> bool:
        """Test Telegram connection"""
        try:
            message = f"""
✅ <b>Bot Connection Test</b>

⏰ <b>Time:</b> {self._vn_time()}
🔧 <b>Bot Status:</b> Online
            """
            
            return self.send_message(message.strip(), "TEST", parse_mode='HTML', force=True)
            
        except Exception as e:
            logger.error(f"Error testing Telegram connection: {e}")
            return False
    
    def send_signal_alert(self, signal: Dict) -> bool:
        """Send signal alert notification"""
        try:
            signal_type = signal.get('type', 'Unknown')
            direction = signal.get('direction', 'Unknown')
            confidence = signal.get('confidence', 0)
            entry_price = signal.get('entry_price', 0)
            
            direction_emoji = '📈' if direction == 'buy' else '📉'
            
            message = f"""
🎯 <b>SIGNAL ALERT</b>

{direction_emoji} <b>Type:</b> {signal_type.title()}
📊 <b>Direction:</b> {direction.upper()}
💰 <b>Entry Price:</b> {entry_price:.5f}
🎯 <b>Confidence:</b> {confidence:.2f}
⏰ <b>Time:</b> {self._vn_time()}
            """
            
            return self.send_message(message.strip(), "SIGNAL", parse_mode='HTML')
            
        except Exception as e:
            logger.error(f"Error sending signal alert: {e}")
            return False
