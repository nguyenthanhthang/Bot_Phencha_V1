"""
Main Entry Point for XAUUSD Trading Bot
Combines live trading and Telegram loop functionality
"""

import sys
import os
import time
import argparse
import threading
from datetime import datetime, timedelta
from typing import Dict, Optional

# Add current directory to path for imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from exec.run_live import LiveTradingBot
from exec.run_paper import PaperTradingBot
from core.notifier import TelegramNotifier
from core.logger import TradeLogger
from core.utils import ConfigUtils


class TradingBotManager:
    """Main trading bot manager with Telegram integration"""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = config_dir
        self.config = self._load_configs()
        self.notifier = TelegramNotifier(self.config['common'])
        self.logger = TradeLogger()
        
        # Bot instances
        self.live_bot = None
        self.paper_bot = None
        self.telegram_thread = None
        
        # Control flags
        self.is_running = False
        self.mode = "paper"  # paper or live
        
    def _load_configs(self) -> Dict:
        """Load configuration files"""
        try:
            common_config = ConfigUtils.load_yaml_config("config/common.yaml")
            sr_config = ConfigUtils.load_yaml_config("config/sr_profile.yaml")
            
            return {
                'common': common_config,
                'sr_profile': sr_config
            }
        except Exception as e:
            print(f"Error loading configs: {e}")
            return {}
    
    def start(self, mode: str = "paper"):
        """Start the trading bot"""
        try:
            self.mode = mode
            self.is_running = True
            
            print(f"Starting XAUUSD Trading Bot in {mode.upper()} mode...")
            print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print("-" * 60)
            
            # Test Telegram connection
            if self.config['common']['telegram']['enable_notifications']:
                if not self.notifier.test_connection():
                    print("Warning: Telegram connection test failed")
            
            # Start Telegram monitoring thread
            if self.config['common']['telegram']['enable_notifications']:
                self.telegram_thread = threading.Thread(target=self._telegram_monitor, daemon=True)
                self.telegram_thread.start()
                print("Telegram monitoring thread started")
            
            # Start appropriate bot
            if mode == "live":
                self.live_bot = LiveTradingBot(self.config_dir)
                self.live_bot.start()
            else:
                self.paper_bot = PaperTradingBot(self.config_dir)
                self.paper_bot.run()
                
        except KeyboardInterrupt:
            print("\nShutting down...")
            self.stop()
        except Exception as e:
            print(f"Error starting bot: {e}")
            self.notifier.send_error_notification(str(e), "Bot Startup")
            self.stop()
    
    def stop(self):
        """Stop the trading bot"""
        try:
            self.is_running = False
            
            if self.live_bot:
                self.live_bot.stop()
            
            print("Trading bot stopped.")
            
        except Exception as e:
            print(f"Error stopping bot: {e}")
    
    def _telegram_monitor(self):
        """Telegram monitoring thread for commands and status updates"""
        try:
            while self.is_running:
                # This would implement Telegram command handling
                # For now, just send periodic status updates
                time.sleep(3600)  # Every hour
                
                if self.is_running:
                    self._send_status_update()
                    
        except Exception as e:
            print(f"Error in Telegram monitor: {e}")
    
    def _send_status_update(self):
        """Send periodic status update"""
        try:
            if not self.config['common']['telegram']['enable_notifications']:
                return
            
            # Get trading stats
            stats = self.logger.get_trading_stats(1)  # Last 1 day
            
            # Get account info (if live mode)
            account_info = ""
            if self.mode == "live" and self.live_bot:
                try:
                    account_info = self.live_bot.mt5.get_account_info()
                    if account_info:
                        balance = account_info.get('balance', 0)
                        equity = account_info.get('equity', 0)
                        account_info = f"💰 Balance: ${balance:.2f}\n📊 Equity: ${equity:.2f}\n"
                except:
                    account_info = ""
            
            # Get active positions
            active_positions = 0
            if self.mode == "live" and self.live_bot:
                try:
                    positions = self.live_bot.mt5.get_positions()
                    active_positions = len(positions)
                except:
                    active_positions = 0
            elif self.mode == "paper" and self.paper_bot:
                active_positions = len(self.paper_bot.paper_positions)
            
            message = f"""
📊 <b>Hourly Status Update</b>

🤖 <b>Mode:</b> {self.mode.upper()}
⏰ <b>Time:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

{account_info}
📈 <b>Active Positions:</b> {active_positions}
📊 <b>Daily Trades:</b> {stats.get('daily_trades', 0)}
💰 <b>Daily P&L:</b> ${stats.get('daily_pnl', 0):.2f}
🎯 <b>Win Rate:</b> {stats.get('win_rate', 0):.1f}%
            """
            
            self.notifier.send_message(message, "STATUS", parse_mode='HTML')
            
        except Exception as e:
            print(f"Error sending status update: {e}")
    
    def send_daily_summary(self):
        """Send daily trading summary"""
        try:
            stats = self.logger.get_trading_stats(1)  # Last 1 day
            
            if self.config['common']['telegram']['enable_notifications']:
                self.notifier.send_daily_summary(stats)
                
        except Exception as e:
            print(f"Error sending daily summary: {e}")


def main():
    """Main function with command line arguments"""
    parser = argparse.ArgumentParser(description='XAUUSD Trading Bot')
    parser.add_argument('--mode', choices=['paper', 'live'], default='paper',
                       help='Trading mode: paper or live (default: paper)')
    parser.add_argument('--config', default='config',
                       help='Configuration directory (default: config)')
    
    args = parser.parse_args()
    
    try:
        # Validate configuration directory
        if not os.path.exists(args.config):
            print(f"Error: Configuration directory '{args.config}' not found")
            return
        
        # Create and start bot manager
        bot_manager = TradingBotManager(args.config)
        bot_manager.start(args.mode)
        
    except Exception as e:
        print(f"Error: {e}")
        return


if __name__ == "__main__":
    main()
