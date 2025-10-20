# 🤖 Hướng dẫn Setup Telegram Bot - Trading Bot

## 📋 Tổng quan

Hệ thống thông báo Telegram hoàn chỉnh cho trading bot với hỗ trợ group chat và commands.

---

## 🔧 1. Cấu hình Telegram Bot

### 1.1 Tạo Bot với @BotFather

```
1. Mở chat với @BotFather
2. Gửi /newbot
3. Đặt tên bot: "PhenCha_V1"
4. Đặt username: "PhenCha_V1_bot"
5. Lưu lại BOT_TOKEN
```

### 1.2 Cấu hình Bot Privacy

```
1. Gửi /mybots
2. Chọn bot "PhenCha_V1"
3. Chọn "Bot Settings"
4. Chọn "Group Privacy"
5. Chọn "Turn off" (Disable)
```

### 1.3 Lấy Chat IDs

```
1. Thêm bot vào group
2. Gửi /start trong group
3. Truy cập: https://api.telegram.org/bot<BOT_TOKEN>/getUpdates
4. Tìm chat_id trong JSON response
```

---

## 📱 2. Thông tin Bot hiện tại

### 2.1 Bot Details

- **Bot Name**: PhenCha_V1
- **Username**: @PhenCha_V1_bot
- **Bot Token**: `8050446390:AAHR6xUiDZHEphc5dLlDexV-mP2fqU_n2q4`
- **Bot Name**: xauusd-bot

### 2.2 Chat IDs

- **Personal Chat**: `1819748325` (Mr.Bo)
- **Group Chat**: `-4919853772` (PhenCha_Bot group)

### 2.3 Group Info

- **Group Name**: PhenCha_Bot
- **Members**: 3 (Mr.Bo, Phước, PhenCha_V1)
- **Privacy**: Disabled (bot có thể đọc tất cả messages)

---

## ⚙️ 3. Cấu hình Config

### 3.1 File: `config/common.yaml`

```yaml
telegram:
  enable_notifications: true
  bot_token: "8050446390:AAHR6xUiDZHEphc5dLlDexV-mP2fqU_n2q4"
  chat_ids:
    - 1819748325 # Chat ID cá nhân
    - -4919853772 # Chat ID của group
  bot_name: "xauusd-bot"
  label: "[XAU LIVE]"
  cooldown_sec: 90
```

---

## 🛠️ 4. Code Implementation

### 4.1 TelegramNotifier Class (`core/notifier.py`)

#### Key Features:

- **Multi-chat support**: Gửi đến nhiều chat_ids
- **Cooldown mechanism**: Tránh spam notifications
- **Error handling**: Exponential backoff khi lỗi mạng
- **Vietnam timezone**: Hiển thị thời gian VN

#### Core Methods:

```python
def send_message_to_chat(self, message: str, chat_id: int, ...)
def send_trade_opened_simple(self, symbol, direction, volume, ...)
def send_trade_closed_simple(self, symbol, direction, volume, ...)
def send_trade_signal(self, signal_type, symbol, price, ...)
def send_error_alert(self, error_type, error_message, ...)
```

### 4.2 Command Handler (`main.py`)

#### Supported Commands:

- `/start` - Hiển thị danh sách commands
- `/profit` - Báo cáo P&L theo thời gian
- `/pendings` - Danh sách lệnh chờ
- `/status` - Trạng thái bot hiện tại
- `/open` - Xem positions đang mở
- `/equity` - Thông tin account
- `/flat` - Đóng tất cả positions
- `/cancelpendings` - Hủy tất cả lệnh chờ

#### Command Processing:

```python
# Check if message is from allowed chat
msg_chat_id = str(msg.get("chat", {}).get("id"))
allowed_chat_ids = [str(cid) for cid in self.notifier.chat_ids]
if msg_chat_id not in allowed_chat_ids:
    continue

# Process command and reply to specific chat
reply_chat_id = msg.get("chat", {}).get("id")
if text.startswith("/start"):
    self._send_ready_help(reply_chat_id)
```

---

## 📨 5. Loại thông báo

### 5.1 Trade Notifications

```
🤖 xauusd-bot - TRADE OPENED ✅
📈 BUY XAUUSDm
💰 Entry: 4352.50
📊 Volume: 0.10 lots
🎫 Ticket: 123456
🔮 Magic: 271100
⏰ Time: 22:15:30 20/10/2025
```

### 5.2 Trade Closed

```
🤖 xauusd-bot - TRADE CLOSED 💰
📈 BUY XAUUSDm
💰 Entry: 4352.50
💸 Exit: 4365.20
📊 Volume: 0.10 lots
🎫 Ticket: 123456
💵 Profit: +$12.70
⏱️ Duration: 2h 15m
⏰ Time: 00:30:45 21/10/2025
```

### 5.3 Trade Signals

```
🤖 xauusd-bot - BREAKOUT 🟢
📈 BUY XAUUSDm
💰 Entry: 4352.50
📊 Volume: 0.10 lots
🛡️ SL: 4322.50
🎯 TP: 4412.50
💵 Risk: $30.00
📝 Reason: Level: 4350.00
⏰ Time: 22:15:30 20/10/2025
```

### 5.4 Error Alerts

```
🚨 xauusd-bot - ERROR ALERT
❌ CONNECTION_ERROR
📝 Message: MT5 connection lost
🔍 Context: SRProfile execute: XAUUSDm
⏰ Time: 22:15:30 20/10/2025
```

---

## 🔄 6. Trade Monitor System

### 6.1 TradeMonitor Class (`core/trade_monitor.py`)

- **Real-time monitoring**: Check positions mỗi 2 giây
- **Auto notifications**: Tự động gửi thông báo khi có trades
- **Magic number filtering**: Chỉ monitor trades của bot

### 6.2 Integration

```python
# In main.py
self.trade_monitor = TradeMonitor(self.notifier)
for strategy in self.strategies:
    if hasattr(strategy, 'magic'):
        self.trade_monitor.add_magic_number(strategy.magic)

# Start monitoring thread
self.trade_monitor_thread = threading.Thread(target=self._trade_monitor_loop, daemon=True)
```

---

## 🚀 7. Setup cho Bot mới

### 7.1 Bước 1: Tạo Bot mới

```
1. Chat với @BotFather
2. /newbot → đặt tên và username
3. Lưu BOT_TOKEN
4. Tắt Group Privacy
```

### 7.2 Bước 2: Lấy Chat IDs

```
1. Thêm bot vào group
2. Gửi /start
3. Lấy chat_id từ getUpdates API
```

### 7.3 Bước 3: Cập nhật Config

```yaml
telegram:
  enable_notifications: true
  bot_token: "YOUR_NEW_BOT_TOKEN"
  chat_ids:
    - YOUR_PERSONAL_CHAT_ID
    - YOUR_GROUP_CHAT_ID
  bot_name: "your-bot-name"
  cooldown_sec: 90
```

### 7.4 Bước 4: Copy Code

```
1. Copy core/notifier.py
2. Copy core/trade_monitor.py
3. Copy command handlers từ main.py
4. Update imports và dependencies
```

---

## 🔧 8. Dependencies

### 8.1 Required Packages

```bash
pip install requests pytz MetaTrader5 pandas pyyaml
```

### 8.2 Key Imports

```python
import requests
import pytz
import MetaTrader5 as mt5
import pandas as pd
import yaml
from datetime import datetime
import threading
import time
```

---

## ⚠️ 9. Lưu ý quan trọng

### 9.1 Bảo mật

- **KHÔNG** share bot token công khai
- **KHÔNG** commit token vào git
- Sử dụng environment variables cho production

### 9.2 Rate Limits

- Telegram API: 30 messages/second
- Bot có cooldown mechanism để tránh spam
- Exponential backoff khi gặp lỗi mạng

### 9.3 Error Handling

- Bot tự động retry khi mất kết nối
- Tạm dừng notifications khi lỗi mạng
- Log errors để debug

---

## 📞 10. Troubleshooting

### 10.1 Bot không phản hồi

```
1. Kiểm tra Group Privacy đã tắt chưa
2. Kiểm tra bot có quyền admin trong group
3. Kiểm tra chat_ids trong config
4. Restart bot
```

### 10.2 Không nhận được thông báo

```
1. Kiểm tra kết nối mạng
2. Kiểm tra bot token
3. Kiểm tra chat_ids
4. Test với sendMessage API
```

### 10.3 Commands không hoạt động

```
1. Kiểm tra bot có đọc được messages không
2. Kiểm tra command handler logic
3. Kiểm tra allowed_chat_ids
```

---

## 🎯 11. Kết luận

Hệ thống Telegram bot này cung cấp:

- ✅ **Multi-chat support** (personal + group)
- ✅ **Real-time trade monitoring**
- ✅ **Comprehensive commands**
- ✅ **Error handling & recovery**
- ✅ **Vietnam timezone support**
- ✅ **Professional notifications**

**Bot sẵn sàng cho production trading!** 🚀

---

_Tạo bởi: AI Assistant_  
_Ngày: 20/10/2025_  
_Version: 1.0_
