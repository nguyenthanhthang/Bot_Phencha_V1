"""
Telegram Notifier
Handles notifications with labels and thread organization
"""

import requests
import json
from datetime import datetime
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Telegram notification system with thread support"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.telegram_config = config.get('telegram', {})
        self.bot_token = self.telegram_config.get('bot_token')
        self.chat_id = self.telegram_config.get('chat_id')
        self.thread_id = self.telegram_config.get('thread_id')
        self.enabled = self.telegram_config.get('enable_notifications', True)
        
        if not self.bot_token or not self.chat_id:
            logger.warning("Telegram bot token or chat ID not configured")
            self.enabled = False
    
    def send_message(self, message: str, label: str = None, 
                    thread_id: int = None, parse_mode: str = 'HTML') -> bool:
        """Send message to Telegram"""
        try:
            if not self.enabled:
                logger.debug("Telegram notifications disabled")
                return False
            
            # Format message with label
            if label:
                formatted_message = f"<b>[{label}]</b>\n{message}"
            else:
                formatted_message = message
            
            # Prepare request data
            data = {
                'chat_id': self.chat_id,
                'text': formatted_message,
                'parse_mode': parse_mode
            }
            
            # Add thread ID if specified
            if thread_id or self.thread_id:
                data['message_thread_id'] = thread_id or self.thread_id
            
            # Send request
            url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
            response = requests.post(url, data=data, timeout=10)
            
            if response.status_code == 200:
                logger.debug("Telegram message sent successfully")
                return True
            else:
                logger.error(f"Telegram API error: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Error sending Telegram message: {e}")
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
            
            message = f"""
🚀 <b>New Trade Opened</b>

📊 <b>Symbol:</b> {symbol}
📈 <b>Direction:</b> {direction.upper()}
💰 <b>Entry Price:</b> {entry_price:.5f}
🛑 <b>Stop Loss:</b> {stop_loss:.5f}
🎯 <b>Take Profit:</b> {take_profit:.5f}
📦 <b>Size:</b> {size}
🎯 <b>Confidence:</b> {confidence:.2f}
🆔 <b>Trade ID:</b> {trade_id}
⏰ <b>Time:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
            """
            
            return self.send_message(message, "TRADE", parse_mode='HTML')
            
        except Exception as e:
            logger.error(f"Error sending trade notification: {e}")
            return False
    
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
{emoji} <b>Trade Update</b>

🆔 <b>Trade ID:</b> {trade_id}
📊 <b>Update:</b> {update_type.replace('_', ' ').title()}
⏰ <b>Time:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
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
            
            return self.send_message(message, "UPDATE", parse_mode='HTML')
            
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
{emoji} <b>News Alert</b>

📰 <b>Event:</b> {event}
⚡ <b>Impact:</b> {impact}
💱 <b>Currency:</b> {currency}
⏰ <b>Time:</b> {datetime_str}
⚠️ <b>Note:</b> Trading may be paused around this time
            """
            
            return self.send_message(message, "NEWS", parse_mode='HTML')
            
        except Exception as e:
            logger.error(f"Error sending news alert: {e}")
            return False
    
    def send_error_notification(self, error_message: str, context: str = None) -> bool:
        """Send error notification"""
        try:
            if not self.telegram_config.get('notify_on_errors', True):
                return True
            
            message = f"""
❌ <b>Error Alert</b>

🚨 <b>Error:</b> {error_message}
📊 <b>Context:</b> {context or 'Unknown'}
⏰ <b>Time:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
            """
            
            return self.send_message(message, "ERROR", parse_mode='HTML')
            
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
📊 <b>Daily Trading Summary</b>

📈 <b>Total Trades:</b> {total_trades}
✅ <b>Winning Trades:</b> {winning_trades}
❌ <b>Losing Trades:</b> {losing_trades}
🎯 <b>Win Rate:</b> {win_rate:.1f}%
{pnl_emoji} <b>Total P&L:</b> ${total_pnl:.2f}
⚠️ <b>Daily Risk Used:</b> {daily_risk:.2f}%
⏰ <b>Date:</b> {datetime.now().strftime('%Y-%m-%d')}
            """
            
            return self.send_message(message, "SUMMARY", parse_mode='HTML')
            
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
🛡️ <b>Guard Status</b>

{status_emoji} <b>Trading Allowed:</b> {'Yes' if can_trade else 'No'}
📊 <b>Session:</b> {session_info.get('current_session', 'None')}
⏰ <b>Session Active:</b> {'Yes' if session_info.get('is_active') else 'No'}

<b>Guard Results:</b>
• Session Filter: {'✅' if guards.get('session_filter') else '❌'}
• Spread Filter: {'✅' if guards.get('spread_filter') else '❌'}
• News Filter: {'✅' if guards.get('news_filter') else '❌'}
• Rollover Filter: {'✅' if guards.get('rollover_filter') else '❌'}
            """
            
            return self.send_message(message, "GUARDS", parse_mode='HTML')
            
        except Exception as e:
            logger.error(f"Error sending guard status: {e}")
            return False
    
    def test_connection(self) -> bool:
        """Test Telegram connection"""
        try:
            message = f"""
🤖 <b>Bot Connection Test</b>

✅ Telegram bot is working correctly
⏰ <b>Time:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
🔧 <b>Bot Status:</b> Online
            """
            
            return self.send_message(message, "TEST", parse_mode='HTML')
            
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
🎯 <b>Signal Alert</b>

{direction_emoji} <b>Type:</b> {signal_type.title()}
📊 <b>Direction:</b> {direction.upper()}
💰 <b>Entry Price:</b> {entry_price:.5f}
🎯 <b>Confidence:</b> {confidence:.2f}
⏰ <b>Time:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
            """
            
            return self.send_message(message, "SIGNAL", parse_mode='HTML')
            
        except Exception as e:
            logger.error(f"Error sending signal alert: {e}")
            return False
