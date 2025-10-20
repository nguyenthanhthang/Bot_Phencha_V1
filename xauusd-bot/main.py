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
from core.trade_monitor import TradeMonitor


class TradingBotManager:
    """Main trading bot manager with Telegram integration"""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = config_dir
        self.config = self._load_configs()
        common_cfg = self.config.get('common', {})
        self.notifier = TelegramNotifier(common_cfg)
        self.logger = TradeLogger()
        self.trade_monitor = TradeMonitor(self.notifier)
        
        # Bot thread
        self.live_thread = None
        self.telegram_thread = None
        self.strategy_thread = None
        self.trade_monitor_thread = None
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
            
            # Register magic numbers for trade monitoring
            for strategy in self.strategies:
                if hasattr(strategy, 'magic'):
                    self.trade_monitor.add_magic_number(strategy.magic)
            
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

            # Start trade monitor thread
            self.trade_monitor_thread = threading.Thread(target=self._trade_monitor_loop, daemon=True)
            self.trade_monitor_thread.start()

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
            chat_ids = tg_cfg.get('chat_ids', [])
            if not (bot_token and chat_ids):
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
                        # Check if message is from allowed chat (personal or group)
                        msg_chat_id = str(msg.get("chat", {}).get("id"))
                        allowed_chat_ids = [str(cid) for cid in self.notifier.chat_ids]
                        if msg_chat_id not in allowed_chat_ids:
                            continue
                        text = (msg.get("text") or "").strip()
                        reply_chat_id = msg.get("chat", {}).get("id")
                        if text.startswith("/start"):
                            self._send_ready_help(reply_chat_id)
                        elif text.startswith("/profit"):
                            self._send_profit_table(reply_chat_id)
                        elif text.startswith("/pendings"):
                            self._send_pendings(reply_chat_id)
                        elif text.startswith("/status"):
                            self._send_status_update(reply_chat_id)
                        elif text.startswith("/open"):
                            self._send_open_positions(reply_chat_id)
                        elif text.startswith("/equity"):
                            self._send_equity_info(reply_chat_id)
                        elif text.startswith("/flat"):
                            self._close_all_positions(reply_chat_id)
                        elif text.startswith("/cancelpendings"):
                            self._cancel_all_pendings(reply_chat_id)
                    # Fallback heartbeat: hourly status
                    time.sleep(1)
                except Exception:
                    time.sleep(2)
                    
        except Exception as e:
            print(f"Error in Telegram monitor: {e}")
    
    def _send_status_update(self, reply_chat_id=None):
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
            
            if reply_chat_id:
                self.notifier.send_message_to_chat(message, reply_chat_id, "STATUS", parse_mode='HTML')
            else:
                self.notifier.send_message(message, "STATUS", parse_mode='HTML')
            
        except Exception as e:
            print(f"Error sending status update: {e}")

    def _send_open_positions(self, reply_chat_id=None):
        """Send open positions info"""
        try:
            import MetaTrader5 as mt5
            positions = mt5.positions_get() or []
            if not positions:
                msg = "<pre>No open positions</pre>"
            else:
                header = "Ticket     Type    Volume   Price      SL        TP        Profit"
                rows = []
                for pos in positions:
                    typ = 'BUY' if pos.type == mt5.POSITION_TYPE_BUY else 'SELL'
                    rows.append(f"{pos.ticket:<10}{typ:<7} {pos.volume:>6.2f}  {pos.price_open:>8.2f}  {pos.sl:>8.2f}  {pos.tp:>8.2f}  {pos.profit:>8.2f}")
                table = "\n".join([header] + rows)
                msg = f"<pre>{table}</pre>"
            
            if reply_chat_id:
                self.notifier.send_message_to_chat(msg, reply_chat_id, label="POSITIONS", parse_mode='HTML', force=True)
            else:
                self.notifier.send_message(msg, label="POSITIONS", parse_mode='HTML', force=True)
        except Exception as e:
            print(f"Error sending open positions: {e}")

    def _send_equity_info(self, reply_chat_id=None):
        """Send account equity info"""
        try:
            import MetaTrader5 as mt5
            ai = mt5.account_info()
            if ai:
                msg = f"""<pre>
Account: {ai.login}
Balance: ${ai.balance:.2f}
Equity: ${ai.equity:.2f}
Margin: ${ai.margin:.2f}
Free Margin: ${ai.margin_free:.2f}
Margin Level: {ai.margin_level:.2f}%
Currency: {ai.currency}
Server: {ai.server}
</pre>"""
            else:
                msg = "<pre>Unable to get account info</pre>"
            
            if reply_chat_id:
                self.notifier.send_message_to_chat(msg, reply_chat_id, label="ACCOUNT", parse_mode='HTML', force=True)
            else:
                self.notifier.send_message(msg, label="ACCOUNT", parse_mode='HTML', force=True)
        except Exception as e:
            print(f"Error sending equity info: {e}")

    def _close_all_positions(self, reply_chat_id=None):
        """Close all open positions"""
        try:
            import MetaTrader5 as mt5
            positions = mt5.positions_get() or []
            if not positions:
                msg = "<pre>No positions to close</pre>"
            else:
                closed_count = 0
                for pos in positions:
                    close_request = {
                        "action": mt5.TRADE_ACTION_DEAL,
                        "symbol": pos.symbol,
                        "volume": pos.volume,
                        "type": mt5.ORDER_TYPE_SELL if pos.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY,
                        "position": pos.ticket,
                        "price": mt5.symbol_info_tick(pos.symbol).bid if pos.type == mt5.POSITION_TYPE_BUY else mt5.symbol_info_tick(pos.symbol).ask,
                        "deviation": 20,
                        "magic": pos.magic,
                        "comment": "Close all positions"
                    }
                    result = mt5.order_send(close_request)
                    if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                        closed_count += 1
                
                msg = f"<pre>Closed {closed_count}/{len(positions)} positions</pre>"
            
            if reply_chat_id:
                self.notifier.send_message_to_chat(msg, reply_chat_id, label="CLOSE ALL", parse_mode='HTML', force=True)
            else:
                self.notifier.send_message(msg, label="CLOSE ALL", parse_mode='HTML', force=True)
        except Exception as e:
            print(f"Error closing positions: {e}")

    def _cancel_all_pendings(self, reply_chat_id=None):
        """Cancel all pending orders"""
        try:
            import MetaTrader5 as mt5
            orders = mt5.orders_get() or []
            if not orders:
                msg = "<pre>No pending orders to cancel</pre>"
            else:
                cancelled_count = 0
                for order in orders:
                    cancel_request = {
                        "action": mt5.TRADE_ACTION_REMOVE,
                        "order": order.ticket
                    }
                    result = mt5.order_send(cancel_request)
                    if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                        cancelled_count += 1
                
                msg = f"<pre>Cancelled {cancelled_count}/{len(orders)} pending orders</pre>"
            
            if reply_chat_id:
                self.notifier.send_message_to_chat(msg, reply_chat_id, label="CANCEL ALL", parse_mode='HTML', force=True)
            else:
                self.notifier.send_message(msg, label="CANCEL ALL", parse_mode='HTML', force=True)
        except Exception as e:
            print(f"Error cancelling orders: {e}")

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

    def _send_ready_help(self, reply_chat_id=None):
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
            if reply_chat_id:
                # Send to specific chat
                self.notifier.send_message_to_chat(msg, reply_chat_id, parse_mode='HTML', force=True)
            else:
                # Send to all configured chats
                self.notifier.send_message(msg, label=None, parse_mode='HTML', force=True)
        except Exception:
            pass

    def _send_profit_table(self, reply_chat_id=None):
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
            if reply_chat_id:
                self.notifier.send_message_to_chat(msg, reply_chat_id, label=None, parse_mode='HTML', force=True)
            else:
                self.notifier.send_message(msg, label=None, parse_mode='HTML', force=True)
        except Exception as e:
            print(f"Error sending profit table: {e}")

    def _send_pendings(self, reply_chat_id=None):
        try:
            cmn = self.config.get('common', {})
            symbol = cmn.get('symbol', 'XAUUSDm')
            orders = mt5.orders_get(symbol=symbol) or []
            if not orders:
                if reply_chat_id:
                    self.notifier.send_message_to_chat("<pre>No pending orders</pre>", reply_chat_id, label=None, parse_mode='HTML', force=True)
                else:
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
            if reply_chat_id:
                self.notifier.send_message_to_chat(f"<pre>{table}</pre>", reply_chat_id, label=None, parse_mode='HTML', force=True)
            else:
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
            # Notify loaded strategies
            active_names = [slot['name'] for slot in self.strategies]
            print("Loaded strategies:", active_names)
            if active_names:
                html = "✅ Bot started\n<b>Strategies:</b> " + ", ".join(active_names)
                try:
                    self.notifier.send_html(html, key="startup", force=True)
                except Exception:
                    pass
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

    def _trade_monitor_loop(self):
        """Trade monitoring loop - checks for trade events"""
        while self.is_running:
            try:
                self.trade_monitor.monitor()
                time.sleep(2)  # Check every 2 seconds
            except Exception as e:
                print(f"Error in trade monitor: {e}")
                time.sleep(5)
    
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
