# 🤖 EURUSD Bot — London ORB (LIVE + Telegram + Trade Monitoring)

Bot giao dịch EURUSD theo chiến lược London ORB, chạy trực tiếp trên MetaTrader 5 (MT5), có thông báo và điều khiển qua Telegram với hệ thống real-time trade monitoring.

---

## ✨ Tính năng chính

- **LIVE trading**: Đặt lệnh chờ 2 chiều theo tín hiệu ORB, tự hủy đối ứng, trailing SL, đóng cuối phiên
- **Real-time Trade Monitoring**: Tự động phát hiện và thông báo khi có trades mới/đóng
- **Multi-chat Support**: Gửi thông báo đến nhiều chat (personal + group)
- **Guard rủi ro**: Giới hạn spread, khóa giờ rollover, khóa giờ tin tức thủ công, daily stop theo R
- **Telegram Commands**: Xem PnL, vị thế, lệnh chờ, equity; lệnh đóng tất cả/cancel tất cả
- **Nhật ký giao dịch**: Ghi `logs/trades.csv` và trạng thái ngày `logs/state.json`

---

## 📁 Kiến trúc thư mục

- `main.py`: Launcher chính với command handlers và trade monitoring
- `exec/run_live.py`: Vòng giao dịch chính (đặt/huỷ/trailing/đóng cuối phiên)
- `exec/teleloop.py`: Lắng nghe lệnh Telegram và phản hồi (legacy)
- `core/notifier.py`: Telegram notifier với multi-chat support
- `core/trade_monitor.py`: Real-time trade monitoring system
- `core/mt5_adapter.py`: Adapter MT5, guard, logger, thống kê
- `strategies/london_orb.py`: Tạo tín hiệu ORB
- `config/common.yaml`: Cấu hình chung (symbol, timezone, risk, Telegram, guards)
- `config/london_orb.yaml`: Tham số chiến lược & phiên giao dịch
- `data/news_manual.csv`: CSV tin tức thủ công (để khóa giao dịch quanh sự kiện)
- `logs/*`: Nơi lưu `state.json` và `trades.csv`

---

## 🖥️ Yêu cầu hệ thống

- Windows 10/11 (khuyến nghị), có cài **MetaTrader 5** và đăng nhập tài khoản đã sẵn sàng giao dịch
- Python 3.10+ (khuyến nghị 3.11/3.12/3.13)
- Quyền mở MT5 từ Python (thư viện `MetaTrader5`)
- Quyền truy cập Internet (gọi API Telegram)

---

## 🚀 Cài đặt nhanh

1. **Clone dự án**

```bash
git clone <your-repo-url> eurusd-bot
cd eurusd-bot
```

2. **Tạo môi trường Python (khuyến nghị)**

```bash
python -m venv .venv
. .venv/Scripts/activate  # PowerShell: . .venv/Scripts/Activate.ps1
```

3. **Cài dependency**

```bash
pip install -r requirements.txt
```

4. **Cài MetaTrader 5**

- Cài MT5 trên máy và đăng nhập tài khoản (real/demo)
- Mở MT5 ít nhất 1 lần để xác nhận đã có dữ liệu symbol

5. **Kiểm tra Python có thể kết nối MT5**

```python
import MetaTrader5 as mt5
mt5.initialize()
print(mt5.version())
mt5.shutdown()
```

---

## ⚙️ Cấu hình

Chỉnh trong `config/common.yaml` và `config/london_orb.yaml`.

### `config/common.yaml` (ví dụ):

```yaml
symbol: "EURUSDm" # trùng tên trong Market Watch
timezone: "Asia/Ho_Chi_Minh"
max_spread_pts: 8
news_manual_csv: "data/news_manual.csv"
rollover_lock: true
rollover_range_local: ["04:59", "05:10"]
risk:
  risk_per_trade_pct: 0.30
  daily_stop_R: 2.0
  equity_stop_pct: 10
telegram:
  enable_notifications: true
  bot_token: "8050446390:AAHR6xUiDZHEphc5dLlDexV-mP2fqU_n2q4"
  chat_ids:
    - 1819748325 # Chat ID cá nhân
    - -4919853772 # Chat ID của group
  bot_name: "eurusd-bot"
  label: "[EURUSD LIVE]"
  cooldown_sec: 90
```

### `config/london_orb.yaml`:

timeframe, tham số ATR/ADX, phiên giao dịch, spread động, giờ hủy/đóng…

### 🔐 Bảo mật Telegram token

- **KHÔNG** commit token thật lên repo công khai
- Cách an toàn: để placeholder trong repo, đưa token thật qua biến môi trường hoặc file local

### 📰 CSV tin tức thủ công

- Chỉnh `data/news_manual.csv` theo lịch team (định dạng tự do cho nội bộ)
- Khi trong cửa sổ `news_window_min`, bot sẽ khóa giao dịch

---

## 🎮 Chạy bot

### Cách 1: One-click launcher (Khuyến nghị)

```bash
python main.py
```

### Cách 2: Tách riêng 2 tiến trình (Legacy)

- LIVE trading loop

```bash
python -m exec.run_live --mode loop --interval 30
```

- Telegram listener

```bash
python -m exec.teleloop
```

### Bot sẽ tự:

- **Real-time monitoring**: Phát hiện trades mới/đóng và gửi thông báo
- **Đồng bộ deals**: Cập nhật `logs/trades.csv` và `today_R`
- **Check guards**: Phiên giao dịch, tin tức, spread, rollover
- **Quản lý positions**: Hủy pending đối ứng, trailing SL theo ATR
- **Đặt lệnh**: 2 pending (BUY_STOP/SELL_STOP) theo tín hiệu ORB
- **Cuối phiên**: Hủy pending/đóng position theo giờ cấu hình

---

## 📱 Điều khiển qua Telegram

Sau khi bật `telegram.enable_notifications=true` và cấu hình token/chat_ids, bot hỗ trợ lệnh:

- `/start` — Hiển thị danh sách commands
- `/profit` — Bảng P&L Today/Week/Month/YTD (có cache tăng tốc)
- `/open` — Danh sách vị thế đang mở
- `/pendings` — Danh sách lệnh chờ
- `/status` — Trạng thái bot hiện tại
- `/equity` — Balance/Equity/Margin/Free
- `/flat` — Đóng tất cả vị thế (theo symbol config)
- `/cancelpendings` — Hủy toàn bộ lệnh chờ (theo symbol config)

### 🔔 Loại thông báo tự động:

- **Trade opened/closed**: Khi có trades mới hoặc đóng
- **Trade signals**: Khi đặt pending orders
- **Daily summary**: Tổng kết ngày nếu có lãi
- **Risk alerts**: Cảnh báo Daily Stop, lỗi hệ thống
- **Session status**: Trạng thái phiên giao dịch

---

## 📊 Nhật ký và dữ liệu

- `logs/trades.csv`: Lịch sử deals đóng, dùng để tổng hợp P&L
- `logs/state.json`: Trạng thái phiên/ngày (today_R, last_deal_id, v.v.)
- `data/news_manual.csv`: Danh sách tin tức thủ công để khóa giao dịch

**Lưu ý**: Đảm bảo thư mục `logs/` tồn tại và có quyền ghi.

---

## ⚠️ Lưu ý rủi ro & an toàn vận hành

- **Luôn test trên tài khoản DEMO** trước khi chạy REAL
- Tham số `lot` hiện đang cố định 0.01 trong `exec/run_live.py` (hàm `place_both`)
- `symbol` phải đúng 100% với Market Watch (ví dụ có hậu tố `m`)
- Spread guard/rollover/news có thể chặn lệnh — kiểm tra log khi không thấy bot vào lệnh
- Daily stop theo `R` dựa trên risk ước tính; kiểm tra lại khi thay đổi logic SL
- **Multi-chat**: Bot sẽ gửi thông báo đến tất cả chat_ids trong config

---

## ❓ FAQ nhanh

**Q:** Không thấy dữ liệu OHLC?  
**A:** Mở chart symbol đó trong MT5 vài phút để tải dữ liệu; kiểm tra timeframe trong `config/london_orb.yaml`.

**Q:** Bot không đặt được pending?  
**A:** Kiểm tra `StopLevel` của broker. Adapter đã tự đẩy giá vào vùng hợp lệ, nhưng nếu quá sát có thể bị từ chối.

**Q:** Không nhận được tin Telegram?  
**A:** Kiểm tra `telegram.enable_notifications`, `bot_token`, `chat_ids`, và kết nối Internet. Nhìn log `[TELEGRAM ERROR]`.

**Q:** Daily stop hoạt động thế nào?  
**A:** Khi `today_R` ≥ `block_after_profit_R` hoặc ≤ `-block_after_loss_R`, bot tạm dừng giao dịch đến ngày hôm sau.

**Q:** Trade monitoring hoạt động ra sao?  
**A:** Bot check positions/orders mỗi 2 giây, tự động phát hiện thay đổi và gửi thông báo đến tất cả chat_ids.

---

## 👨‍💻 Dành cho dev trong team

- **Code chính** đọc từ `config/*.yaml`, tránh hard-code thông số chiến lược ở nơi khác
- **Multi-chat support**: `core/notifier.py` hỗ trợ gửi đến nhiều chat_ids
- **Trade monitoring**: `core/trade_monitor.py` real-time monitoring với threading
- **Command handlers**: `main.py` tích hợp đầy đủ command processing
- **Nếu cần sửa** thông số khối lượng/SL/TP, xem `exec/run_live.py` (hàm `place_both`)
- **Thư viện MT5** dùng trực tiếp `MetaTrader5` — xem `core/mt5_adapter.py` để mở rộng
- **Khi sửa cấu trúc log**, cập nhật `core/logger.py` và phần đọc thống kê `core/stats.py`

---

## 📄 Giấy phép

Nội bộ team. Không phát hành công khai nếu chưa loại bỏ thông tin nhạy cảm (token, chat_id, dữ liệu cá nhân).

---

## 🎯 Tính năng mới v2.0

✅ **Multi-chat Support** - Gửi thông báo đến nhiều chat (personal + group)  
✅ **Real-time Trade Monitoring** - Tự động phát hiện và thông báo trades  
✅ **Enhanced Command System** - Commands đầy đủ với error handling  
✅ **Professional Notifications** - Format thông báo chuyên nghiệp  
✅ **Vietnam Timezone Support** - Hiển thị thời gian Việt Nam  
✅ **Thread Safety** - Cooldown mechanism với thread safety

**Bot sẵn sàng cho production trading!** 🚀
