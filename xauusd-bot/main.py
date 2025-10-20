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
import requests
import pandas as pd
import MetaTrader5 as mt5
from core.datafeeds import init_mt5, ohlc
import yaml
from strategies.registry import build as build_strategy

# Add current directory to path for imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from exec.run_live import main_loop
from core.notifier import TelegramNotifier
from core.logger import TradeLogger
from core.utils import ConfigUtils


class TradingBotManager:
    """Main trading bot manager with Telegram integration"""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = config_dir
        self.config = self._load_configs()
        common_cfg = self.config.get('common', {})
        self.notifier = TelegramNotifier(common_cfg)
        self.logger = TradeLogger()
        
        # Bot thread
        self.live_thread = None
        self.telegram_thread = None
        self.strategy_thread = None
        self.strategies = []
        
        # Control flags
        self.is_running = False
        self.mode = "live"
        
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
    
    def start(self, mode: str = "live"):
        """Start the trading bot"""
        try:
            self.mode = "live"
            self.is_running = True
            
            print(f"Starting XAUUSD Trading Bot in {mode.upper()} mode...")
            print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print("-" * 60)
            
            # Test Telegram connection
            tg = self.config.get('common', {}).get('telegram', {})
            if tg.get('enable_notifications', False):
                if not self.notifier.test_connection():
                    print("Warning: Telegram connection test failed")
                else:
                    print("Telegram connection OK")

            # Preflight MT5 connectivity test (account + symbol + rates)
            self._preflight_mt5()

            # Load strategies from config
            self._load_strategies()
            
            # Start Telegram monitoring thread
            if tg.get('enable_notifications', False):
                self.telegram_thread = threading.Thread(target=self._telegram_monitor, daemon=True)
                self.telegram_thread.start()
                print("Telegram monitoring thread started")
            
            # Start live loop in background thread
            self.live_thread = threading.Thread(target=lambda: main_loop(30), daemon=True)
            self.live_thread.start()

            # Start strategies loop thread
            self.strategy_thread = threading.Thread(target=self._strategies_loop, daemon=True)
            self.strategy_thread.start()

            print("Bot is running. Press Ctrl+C to stop.")
            # Keep main thread alive
            while self.is_running:
                time.sleep(1)
                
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
            
            # Live loop thread is daemon; it will stop with process
            
            print("Trading bot stopped.")
            
        except Exception as e:
            print(f"Error stopping bot: {e}")
    
    def _telegram_monitor(self):
        """Telegram monitoring thread for commands and status updates"""
        try:
            tg_cfg = self.config.get('common', {}).get('telegram', {})
            bot_token = tg_cfg.get('bot_token')
            chat_id = tg_cfg.get('chat_id')
            if not (bot_token and chat_id):
                return
            base = f"https://api.telegram.org/bot{bot_token}"
            update_offset = None
            # Send ready message once
            self._send_ready_help()
            while self.is_running:
                try:
                    params = {"timeout": 25}
                    if update_offset is not None:
                        params["offset"] = update_offset
                    resp = requests.get(f"{base}/getUpdates", params=params, timeout=30)
                    data = resp.json()
                    if not data.get("ok"):
                        time.sleep(2)
                        continue
                    for upd in data.get("result", []):
                        update_offset = upd["update_id"] + 1
                        msg = upd.get("message") or upd.get("edited_message")
                        if not msg:
                            continue
                        if chat_id and str(msg.get("chat", {}).get("id")) != str(chat_id):
                            continue
                        text = (msg.get("text") or "").strip()
                        if text.startswith("/start"):
                            self._send_ready_help()
                        elif text.startswith("/profit"):
                            self._send_profit_table()
                        elif text.startswith("/pendings"):
                            self._send_pendings()
                        elif text.startswith("/status"):
                            self._send_status_update()
                    # Fallback heartbeat: hourly status
                    time.sleep(1)
                except Exception:
                    time.sleep(2)
                    
        except Exception as e:
            print(f"Error in Telegram monitor: {e}")
    
    def _send_status_update(self):
        """Send periodic status update"""
        try:
            tg = self.config.get('common', {}).get('telegram', {})
            if not tg.get('enable_notifications', False):
                return
            
            # Get trading stats
            stats = self.logger.get_trading_stats(1)  # Last 1 day
            
            # Account info (optional): not available without direct MT5 access here
            account_info = ""
            
            # Active positions (optional)
            active_positions = 0
            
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

    def _preflight_mt5(self):
        try:
            common = self.config.get('common', {})
            symbol = common.get('symbol', 'XAUUSDm')
            tz = common.get('timezone', 'Asia/Ho_Chi_Minh')
            init_mt5()
            ai = mt5.account_info()
            if ai is None:
                msg = "MT5 account_info() returned None"
                print(msg)
                self.notifier.send_error_notification(msg, context="MT5 Preflight")
                return
            si = mt5.symbol_info(symbol)
            tick = mt5.symbol_info_tick(symbol)
            if not (si and tick):
                msg = f"Symbol {symbol} not available"
                print(msg)
                self.notifier.send_error_notification(msg, context="MT5 Preflight")
                return
            try:
                _ = ohlc(symbol, "M1", bars=50, tz=tz)
            except Exception as e:
                msg = f"OHLC fetch failed: {e}"
                print(msg)
                self.notifier.send_error_notification(msg, context="MT5 Preflight")
                return
            # Success message
            bal = getattr(ai, 'balance', 0.0)
            eq = getattr(ai, 'equity', 0.0)
            msg = f"Account OK | Balance: ${bal:.2f} | Equity: ${eq:.2f}\nSymbol: {symbol} | Bid/Ask: {getattr(tick,'bid',0):.2f}/{getattr(tick,'ask',0):.2f}"
            print(msg)
            self.notifier.send_message(msg, label="PRE-FLIGHT", parse_mode='HTML', force=True)
        except Exception as e:
            print(f"Preflight MT5 error: {e}")
            try:
                self.notifier.send_error_notification(str(e), context="MT5 Preflight")
            except Exception:
                pass

    def _send_ready_help(self):
        try:
            help_text = (
                "<b>Commands:</b>\n"
                "/profit    📈 P&L stats\n"
                "/open      🟢 Positions\n"
                "/pendings  ⏳ Orders\n"
                "/equity    💼 Account\n"
                "/flat      🔴 Close all\n"
                "/cancelpendings  🧹 Cancel orders"
            )
            msg = f"✅ ready\n\n<pre>{help_text}</pre>"
            self.notifier.send_message(msg, label=None, parse_mode='HTML', force=True)
        except Exception:
            pass

    def _send_profit_table(self):
        try:
            # Load trades
            df = pd.DataFrame()
            try:
                df = pd.read_csv(self.logger.trades_file)
                if not df.empty:
                    df['timestamp'] = pd.to_datetime(df['timestamp'])
            except Exception:
                df = pd.DataFrame()
            now = datetime.now()
            rows = []
            def period(name, mask_func):
                if df.empty:
                    trades = 0; pnl = 0.0; r = 0.0
                else:
                    m = mask_func(df)
                    d = df[m]
                    trades = int(len(d))
                    pnl = float(d['pnl'].fillna(0).sum())
                    r = 0.0
                sign = "+" if pnl > 0 else ("" if pnl == 0 else "")
                return f"{name:<11}{trades:>7}    {sign}{pnl:>6.2f}    {r:>5.2f}"
            # Build masks
            today = now.date()
            iso_year, iso_week, _ = now.isocalendar()
            last_week = (now - timedelta(days=7))
            ly, lw, _ = last_week.isocalendar()
            this_month = (now.year, now.month)
            last_month = (now.year if now.month>1 else now.year-1, 12 if now.month==1 else now.month-1)
            def mask_today(d):
                return d['timestamp'].dt.date == today
            def mask_this_week(d):
                return (d['timestamp'].dt.isocalendar().year == iso_year) & (d['timestamp'].dt.isocalendar().week == iso_week)
            def mask_last_week(d):
                return (d['timestamp'].dt.isocalendar().year == ly) & (d['timestamp'].dt.isocalendar().week == lw)
            def mask_this_month(d):
                return (d['timestamp'].dt.year == this_month[0]) & (d['timestamp'].dt.month == this_month[1])
            def mask_last_month(d):
                return (d['timestamp'].dt.year == last_month[0]) & (d['timestamp'].dt.month == last_month[1])
            def mask_ytd(d):
                return d['timestamp'].dt.year == now.year
            header = "Period       Trades    PnL($)    R"
            rows.append(period("Today", mask_today))
            rows.append(period("This Week", mask_this_week))
            rows.append(period("Last Week", mask_last_week))
            rows.append(period("This Month", mask_this_month))
            rows.append(period("Last Month", mask_last_month))
            rows.append(period("YTD", mask_ytd))
            table = "\n".join([header] + rows)
            msg = f"<pre>{table}</pre>"
            self.notifier.send_message(msg, label=None, parse_mode='HTML', force=True)
        except Exception as e:
            print(f"Error sending profit table: {e}")

    def _send_pendings(self):
        try:
            cmn = self.config.get('common', {})
            symbol = cmn.get('symbol', 'XAUUSDm')
            orders = mt5.orders_get(symbol=symbol) or []
            if not orders:
                self.notifier.send_message("<pre>No pending orders</pre>", label=None, parse_mode='HTML', force=True)
                return
            header = f"Ticket     Type    Volume   Price      SL        Comment"
            rows = []
            for o in orders:
                typ = 'BUY_LIM' if o.type == mt5.ORDER_TYPE_BUY_LIMIT else (
                      'SELL_LIM' if o.type == mt5.ORDER_TYPE_SELL_LIMIT else (
                      'BUY_STP' if o.type == mt5.ORDER_TYPE_BUY_STOP else (
                      'SELL_STP' if o.type == mt5.ORDER_TYPE_SELL_STOP else str(o.type))))
                rows.append(f"{o.ticket:<10}{typ:<7} {o.volume:>6.2f}  {o.price:>8.2f}  {getattr(o,'sl',0):>8.2f}  {getattr(o,'comment','')[:18]}")
            table = "\n".join([header] + rows)
            self.notifier.send_message(f"<pre>{table}</pre>", label=None, parse_mode='HTML', force=True)
        except Exception as e:
            print(f"Error sending pendings: {e}")
            try:
                self.notifier.send_error_notification(str(e), context="/pendings")
            except Exception:
                pass

    def _load_strategies(self):
        try:
            self.strategies = []
            cmn = self.config.get('common', {})
            active = cmn.get('active_strategies', [])
            deps = {
                "mt": mt5,
                "risk": None,
                "guards": None,
                "notify": self.notifier,
                "logger": self.logger,
                "symbol": cmn.get('symbol', 'XAUUSDm')
            }
            for s in active:
                if not s.get('enabled', True):
                    continue
                try:
                    scfg = {}
                    path = s.get('config_path')
                    if path and os.path.exists(path):
                        with open(path, 'r', encoding='utf-8') as f:
                            scfg = yaml.safe_load(f) or {}
                    inst = build_strategy(s.get('name'), scfg, deps)
                    self.strategies.append({
                        'name': inst.name,
                        'inst': inst,
                        'cooldown': int(s.get('cooldown_sec', 30)),
                        'last': 0.0,
                    })
                except Exception as e:
                    self.notifier.send_error_notification(str(e), context=f"Strategy load: {s}")
        except Exception as e:
            print(f"Error loading strategies: {e}")

    def _strategies_loop(self):
        try:
            run_mode = (self.config.get('common', {}).get('run_mode') or 'live').lower()
            TICK_SEC = 5
            while self.is_running:
                now = datetime.now()
                for slot in self.strategies:
                    inst = slot['inst']
                    cd = slot['cooldown']
                    last = slot['last']
                    if time.time() - last < cd:
                        continue
                    try:
                        if run_mode == 'paper':
                            plan = inst.plan(now)
                            if plan:
                                self.notifier.send_message(
                                    f"Plan {inst.name} {plan.symbol} {plan.side}",
                                    label=inst.name.upper(),
                                    parse_mode='HTML'
                                )
                        else:
                            inst.execute(now)
                        slot['last'] = time.time()
                    except Exception as e:
                        self.notifier.send_error_notification(str(e), context=f"Strategy run: {inst.name}")
                time.sleep(TICK_SEC)
        except Exception as e:
            print(f"Error in strategies loop: {e}")
    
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
    parser.add_argument('--mode', choices=['live'], default='live',
                       help='Trading mode: live (default: live)')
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
        bot_manager.start("live")
        
    except Exception as e:
        print(f"Error: {e}")
        return


if __name__ == "__main__":
    main()
