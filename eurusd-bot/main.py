# main.py — one-click launcher (LIVE + Telegram + Trade Monitoring)
import threading, time, requests, yaml, json
from pathlib import Path
from datetime import datetime
import pytz

# ---- LIVE executor (đặt pending, hủy đối ứng, trailing, đóng cuối phiên)
from exec.run_live import main_once as live_once

# ---- Core modules
from core.notifier import TelegramNotifier
from core.trade_monitor import TradeMonitor
from core.mt5_adapter import MT5
from core.stats import load_trades, period_stats, render_table

ROOT = Path(__file__).resolve().parent

class EURUSDBot:
    def __init__(self):
        # Load config
        self.config = yaml.safe_load((ROOT/"config/common.yaml").open("r", encoding="utf-8"))
        self.tz = pytz.timezone(self.config.get("timezone", "Asia/Ho_Chi_Minh"))
        
        # Initialize components
        self.mt = MT5(self.config["timezone"])
        self.mt.init()
        
        # Initialize notifier with multi-chat support
        tg_config = self.config.get("telegram", {})
        if tg_config.get("enable_notifications", False):
            self.notifier = TelegramNotifier(
                bot_token=tg_config["bot_token"],
                chat_ids=tg_config["chat_ids"],
                cooldown_sec=tg_config.get("cooldown_sec", 90),
                bot_name=tg_config.get("bot_name", "eurusd-bot"),
                label=tg_config.get("label", "[EURUSD LIVE]")
            )
        else:
            self.notifier = None
            
        # Initialize trade monitor
        self.trade_monitor = TradeMonitor(self.notifier, self.config["timezone"])
        self.trade_monitor.add_magic_number(271001)  # Magic number for EURUSD bot
        
        # Threading
        self.running = False
        self.threads = []
        
        # Telegram polling
        self.offset = None
        self.session = requests.Session()
        self.session.headers.update({"Connection": "keep-alive"})

    def start(self):
        """Start all bot components"""
        if self.running:
            print("[BOT] Already running")
            return
            
        self.running = True
        print("Starting EURUSD bot (LIVE + Telegram + Trade Monitoring)…")
        
        # Start live trading loop
        t1 = threading.Thread(target=self._live_loop, daemon=True)
        t1.start()
        self.threads.append(t1)
        
        # Start trade monitoring
        if self.notifier:
            self.trade_monitor.start_monitoring(interval=2.0)
            t2 = threading.Thread(target=self._telegram_loop, daemon=True)
            t2.start()
            self.threads.append(t2)
            
            # Send startup notification
            self.notifier.send_session_status("STARTED", f"Trading session begins for {self.config['symbol']}")
        
        print("[BOT] All components started")

    def stop(self):
        """Stop all bot components"""
        if not self.running:
            return
            
        self.running = False
        print("[BOT] Stopping...")
        
        # Stop trade monitoring
        self.trade_monitor.stop_monitoring()
        
        # Send shutdown notification
        if self.notifier:
            self.notifier.send_session_status("STOPPED", "Bot shutdown requested")
        
        print("[BOT] Stopped")

    def _live_loop(self, interval=30):
        """Live trading loop"""
        while self.running:
            try:
                live_once(debug=True)
            except Exception as e:
                print("[LIVE ERROR]", e)
                if self.notifier:
                    self.notifier.send_error_alert(
                        "Live Trading Error",
                        str(e)[:100],
                        "Main trading loop"
                    )
            time.sleep(interval)

    def _telegram_loop(self):
        """Telegram command handler loop"""
        if not self.notifier:
            return
            
        # Send ready message to all chats
        for chat_id in self.notifier.chat_ids:
            self.notifier.send_ready_help(chat_id)
        
        base_url = f"https://api.telegram.org/bot{self.config['telegram']['bot_token']}"
        
        while self.running:
            try:
                # Long polling
                params = {
                    "offset": self.offset, 
                    "timeout": 20, 
                    "allowed_updates": ["message"]
                }
                r = self.session.get(f"{base_url}/getUpdates", params=params, timeout=25)
                data = r.json()
                
                for update in data.get("result", []):
                    self.offset = update["update_id"] + 1
                    msg = update.get("message") or update.get("edited_message")
                    if not msg:
                        continue
                    
                    # Check if message is from allowed chat
                    msg_chat_id = str(msg.get("chat", {}).get("id"))
                    allowed_chat_ids = [str(cid) for cid in self.notifier.chat_ids]
                    if msg_chat_id not in allowed_chat_ids:
                        continue
                    
                    # Process command
                    text = (msg.get("text") or "").strip().lower()
                    reply_chat_id = msg.get("chat", {}).get("id")
                    self._handle_command(text, reply_chat_id)
                    
            except Exception as e:
                print(f"[TELEGRAM ERROR] {e}")
                time.sleep(1)

    def _handle_command(self, text: str, chat_id: int):
        """Handle Telegram commands"""
        if not self.notifier:
            return
            
        try:
            if text.startswith("/start"):
                self.notifier.send_ready_help(chat_id)
                
            elif text.startswith("/profit"):
                self._handle_profit_command(chat_id)
                
            elif text.startswith("/pendings"):
                self._handle_pendings_command(chat_id)
                
            elif text.startswith("/status"):
                self._handle_status_command(chat_id)
                
            elif text.startswith("/open"):
                self._handle_open_command(chat_id)
                
            elif text.startswith("/equity"):
                self._handle_equity_command(chat_id)
                
            elif text.startswith("/flat"):
                self._handle_flat_command(chat_id)
                
            elif text.startswith("/cancelpendings"):
                self._handle_cancelpendings_command(chat_id)
                
        except Exception as e:
            print(f"[COMMAND ERROR] {e}")
            self.notifier.send_error_alert(
                "Command Error",
                str(e)[:100],
                f"Command: {text[:20]}"
            )

    def _handle_profit_command(self, chat_id: int):
        """Handle /profit command"""
        try:
            df = load_trades(str(ROOT/"logs/trades.csv"), self.config["timezone"])
            stats = period_stats(df, datetime.now(self.tz))
            table = render_table(stats)
            
            now = datetime.now(self.tz)
            header = f"📈 <b>{self.config['telegram']['bot_name']}</b> · {self.config['symbol']}\n<code>{now.strftime('%H:%M %d/%m')}</code>\n"
            
            self.notifier.send_message_to_chat(header + table, chat_id, key="profit")
        except Exception as e:
            self.notifier.send_message_to_chat("❌ Không thể tải dữ liệu P&L", chat_id, key="profit_error")

    def _handle_pendings_command(self, chat_id: int):
        """Handle /pendings command"""
        try:
            orders = self.mt.list_pendings(tz=self.config["timezone"])
            if not orders:
                html = "⏳ <b>eurusd-bot</b> · Orders\n<i>No orders</i>"
            else:
                lines = [("Ticket", "Type", "Vol", "Price")]
                for o in orders:
                    lines.append((
                        str(o["ticket"]), o["type"], f"{o['volume']:.2f}",
                        f"{o['price']:.5f}"
                    ))
                
                widths = [8, 10, 6, 10]
                table_lines = []
                for row in lines:
                    line_parts = []
                    for i, cell in enumerate(row):
                        if i == 0:
                            line_parts.append(cell.ljust(widths[i]))
                        else:
                            line_parts.append(cell.rjust(widths[i]))
                    table_lines.append("  ".join(line_parts))
                
                html = f"⏳ <b>eurusd-bot</b> · Orders\n<pre>{chr(10).join(table_lines)}</pre>"
            
            self.notifier.send_message_to_chat(html, chat_id, key="pendings")
        except Exception as e:
            self.notifier.send_message_to_chat("❌ Không thể tải danh sách orders", chat_id, key="pendings_error")

    def _handle_status_command(self, chat_id: int):
        """Handle /status command"""
        try:
            stats = self.trade_monitor.get_stats()
            positions = self.trade_monitor.get_current_positions()
            orders = self.trade_monitor.get_current_orders()
            
            html = f"""
📊 <b>eurusd-bot</b> · Status

🔄 <b>Monitoring:</b> {'✅' if stats['monitoring'] else '❌'}
🎯 <b>Magic Numbers:</b> {', '.join(map(str, stats['magic_numbers']))}
🟢 <b>Active Positions:</b> {stats['active_positions']}
⏳ <b>Active Orders:</b> {stats['active_orders']}
⏰ <b>Last Check:</b> <code>{stats['last_check'][:19]}</code>
            """.strip()
            
            self.notifier.send_message_to_chat(html, chat_id, key="status")
        except Exception as e:
            self.notifier.send_message_to_chat("❌ Không thể tải trạng thái bot", chat_id, key="status_error")

    def _handle_open_command(self, chat_id: int):
        """Handle /open command"""
        try:
            positions = self.mt.list_positions(tz=self.config["timezone"])
            if not positions:
                html = "🟢 <b>eurusd-bot</b> · Positions\n<i>No positions</i>"
            else:
                pnl = sum(p["profit"] for p in positions)
                lines = [("Ticket", "Side", "Vol", "Price", "P/L")]
                for p in positions:
                    lines.append((
                        str(p["ticket"]), p["type"], f"{p['volume']:.2f}",
                        f"{p['price']:.5f}", f"{p['profit']:.2f}"
                    ))
                
                widths = [8, 8, 6, 10, 8]
                table_lines = []
                for row in lines:
                    line_parts = []
                    for i, cell in enumerate(row):
                        if i == 0:
                            line_parts.append(cell.ljust(widths[i]))
                        else:
                            line_parts.append(cell.rjust(widths[i]))
                    table_lines.append("  ".join(line_parts))
                
                html = f"🟢 <b>eurusd-bot</b> · Positions\n<pre>{chr(10).join(table_lines)}</pre>\n<b>Total:</b> {pnl:.2f} $"
            
            self.notifier.send_message_to_chat(html, chat_id, key="open")
        except Exception as e:
            self.notifier.send_message_to_chat("❌ Không thể tải danh sách positions", chat_id, key="open_error")

    def _handle_equity_command(self, chat_id: int):
        """Handle /equity command"""
        try:
            s = self.mt.account_summary()
            html = f"""
💼 <b>eurusd-bot</b> · Account
<pre>
Balance: ${s.get('balance',0):.2f}
Equity : ${s.get('equity',0):.2f}
Margin : ${s.get('margin',0):.2f}
Free   : ${s.get('free_margin',0):.2f}
</pre>
            """.strip()
            
            self.notifier.send_message_to_chat(html, chat_id, key="equity")
        except Exception as e:
            self.notifier.send_message_to_chat("❌ Không thể tải thông tin account", chat_id, key="equity_error")

    def _handle_flat_command(self, chat_id: int):
        """Handle /flat command"""
        try:
            n = self.mt.close_all_positions(symbol=self.config["symbol"])
            self.notifier.send_message_to_chat(f"🛑 <b>eurusd-bot</b> · Closed <b>{n}</b> positions", chat_id, key="flat")
        except Exception as e:
            self.notifier.send_message_to_chat(f"❌ Lỗi khi đóng positions: {str(e)[:50]}", chat_id, key="flat_error")

    def _handle_cancelpendings_command(self, chat_id: int):
        """Handle /cancelpendings command"""
        try:
            count = self.mt.cancel_pendings(symbol=self.config["symbol"])
            self.notifier.send_message_to_chat(f"🧹 <b>eurusd-bot</b> · Cancelled <b>{count}</b> orders", chat_id, key="cancelpendings")
        except Exception as e:
            self.notifier.send_message_to_chat(f"❌ Lỗi khi hủy orders: {str(e)[:50]}", chat_id, key="cancelpendings_error")

def main():
    """Main entry point"""
    bot = EURUSDBot()
    
    try:
        bot.start()
        # Keep main thread alive
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        print("\nShutting down...")
        bot.stop()

if __name__ == "__main__":
    main()