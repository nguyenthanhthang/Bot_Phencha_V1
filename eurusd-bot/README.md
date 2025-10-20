### EURUSD Bot — London ORB (LIVE + Telegram)

Bot giao dịch EURUSD theo chiến lược London ORB, chạy trực tiếp trên MetaTrader 5 (MT5), có thông báo và điều khiển qua Telegram.

---

## Tính năng chính

- **LIVE trading**: Đặt lệnh chờ 2 chiều theo tín hiệu ORB, tự hủy đối ứng, trailing SL, đóng cuối phiên.
- **Guard rủi ro**: Giới hạn spread, khóa giờ rollover, khóa giờ tin tức thủ công, daily stop theo R.
- **Theo dõi & điều khiển** qua Telegram: xem PnL, vị thế, lệnh chờ, equity; lệnh đóng tất cả/cancel tất cả.
- **Nhật ký giao dịch**: Ghi `logs/trades.csv` và trạng thái ngày `logs/state.json`.

---

## Kiến trúc thư mục

- `main.py`: Launcher chạy song song LIVE loop + Telegram listener
- `exec/run_live.py`: Vòng giao dịch chính (đặt/huỷ/trailing/đóng cuối phiên)
- `exec/teleloop.py`: Lắng nghe lệnh Telegram và phản hồi
- `core/*`: Adapter MT5, guard, logger, notifier, thống kê
- `strategies/london_orb.py`: Tạo tín hiệu ORB
- `config/common.yaml`: Cấu hình chung (symbol, timezone, risk, Telegram, guards)
- `config/london_orb.yaml`: Tham số chiến lược & phiên giao dịch
- `data/news_manual.csv`: CSV tin tức thủ công (để khóa giao dịch quanh sự kiện)
- `logs/*`: Nơi lưu `state.json` và `trades.csv`

---

## Yêu cầu hệ thống

- Windows 10/11 (khuyến nghị), có cài **MetaTrader 5** và đăng nhập tài khoản đã sẵn sàng giao dịch
- Python 3.10+ (khuyến nghị 3.11/3.12/3.13)
- Quyền mở MT5 từ Python (thư viện `MetaTrader5`)
- Quyền truy cập Internet (gọi API Telegram)

---

## Cài đặt nhanh

1. Clone dự án

```bash
git clone <your-repo-url> eurusd-bot
cd eurusd-bot
```

2. Tạo môi trường Python (khuyến nghị)

```bash
python -m venv .venv
. .venv/Scripts/activate  # PowerShell: . .venv/Scripts/Activate.ps1
```

3. Cài dependency

```bash
pip install -r requirements.txt
```

4. Cài MetaTrader 5

- Cài MT5 trên máy và đăng nhập tài khoản (real/demo)
- Mở MT5 ít nhất 1 lần để xác nhận đã có dữ liệu symbol

5. Kiểm tra Python có thể kết nối MT5

```python
import MetaTrader5 as mt5
mt5.initialize()
print(mt5.version())
mt5.shutdown()
```

---

## Cấu hình

Chỉnh trong `config/common.yaml` và `config/london_orb.yaml`.

- `config/common.yaml` (ví dụ):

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
  enabled: true
  bot_token: "8050446390:AAHR6xUiDZHEphc5dLlDexV-mP2fqU_n2q4"
  chat_id: 1819748325
  cooldown_sec: 120
```

- `config/london_orb.yaml`: timeframe, tham số ATR/ADX, phiên giao dịch, spread động, giờ hủy/đóng…

### Bảo mật Telegram token

- Không commit token thật lên repo công khai.
- Cách an toàn: để placeholder trong repo (`<TELEGRAM_BOT_TOKEN>`), đưa token thật qua biến môi trường hoặc file local.

### CSV tin tức thủ công

- Chỉnh `data/news_manual.csv` theo lịch team (định dạng tự do cho nội bộ). Khi trong cửa sổ `news_window_min`, bot sẽ khóa giao dịch.

---

## Chạy bot

Chạy cả LIVE loop và Telegram listener (đề xuất cách 1 dưới đây).

### Cách 1: one-click launcher

```bash
python main.py
```

### Cách 2: tách riêng 2 tiến trình

- LIVE trading loop

```bash
python -m exec.run_live --mode loop --interval 30
```

- Telegram listener

```bash
python -m exec.teleloop
```

Bot sẽ tự:

- Đồng bộ deals đóng -> cập nhật `logs/trades.csv` và `today_R`
- Check guards: phiên giao dịch, tin tức, spread, rollover
- Nếu có position: hủy pending đối ứng, trailing SL theo ATR
- Nếu chưa có: đặt 2 pending (BUY_STOP/SELL_STOP) theo tín hiệu ORB
- Cuối phiên: hủy pending/đóng position theo giờ cấu hình

---

## Điều khiển qua Telegram

Sau khi bật `telegram.enabled=true` và cấu hình token/chat_id, bot hỗ trợ lệnh:

- `/profit` — Bảng P&L Today/Week/Month/YTD (có cache tăng tốc)
- `/open` — Danh sách vị thế đang mở
- `/pendings` — Danh sách lệnh chờ
- `/equity` — Balance/Equity/Margin/Free
- `/flat` — Đóng tất cả vị thế (theo symbol config)
- `/cancelpendings` — Hủy toàn bộ lệnh chờ (theo symbol config)

Bot cũng gửi thông báo: mở/đóng lệnh, lãi ngày, cảnh báo Daily Stop, trạng thái phiên, lỗi.

---

## Nhật ký và dữ liệu

- `logs/trades.csv`: lịch sử deals đóng, dùng để tổng hợp P&L
- `logs/state.json`: trạng thái phiên/ngày (today_R, last_deal_id, v.v.)
- `data/news_manual.csv`: danh sách tin tức thủ công để khóa giao dịch

Đảm bảo thư mục `logs/` tồn tại và có quyền ghi.

---

## Lưu ý rủi ro & an toàn vận hành

- Luôn test trên tài khoản DEMO trước khi chạy REAL.
- Tham số `lot` hiện đang cố định 0.01 trong `exec/run_live.py` (hàm `place_both`). Nếu muốn thay đổi, chỉnh cẩn thận.
- `symbol` phải đúng 100% với Market Watch (ví dụ có hậu tố `m`).
- Spread guard/rollover/news có thể chặn lệnh — kiểm tra log khi không thấy bot vào lệnh.
- Daily stop theo `R` dựa trên risk ước tính; kiểm tra lại khi thay đổi logic SL.

---

## FAQ nhanh

**Q:** Không thấy dữ liệu OHLC?  
**A:** Mở chart symbol đó trong MT5 vài phút để tải dữ liệu; kiểm tra timeframe trong `config/london_orb.yaml`.

**Q:** Bot không đặt được pending?  
**A:** Kiểm tra `StopLevel` của broker. Adapter đã tự đẩy giá vào vùng hợp lệ, nhưng nếu quá sát có thể bị từ chối.

**Q:** Không nhận được tin Telegram?  
**A:** Kiểm tra `telegram.enabled`, `bot_token`, `chat_id`, và kết nối Internet. Nhìn log `[TELEGRAM ERROR]`.

**Q:** Daily stop hoạt động thế nào?  
**A:** Khi `today_R` ≥ `block_after_profit_R` hoặc ≤ `-block_after_loss_R`, bot tạm dừng giao dịch đến ngày hôm sau.

---

## Dành cho dev trong team

- Code chính đọc từ `config/*.yaml`, tránh hard-code thông số chiến lược ở nơi khác.
- Nếu cần sửa thông số khối lượng/SL/TP, xem `exec/run_live.py` (hàm `place_both`).
- Thư viện MT5 dùng trực tiếp `MetaTrader5` — xem `core/mt5_adapter.py` để mở rộng.
- Khi sửa cấu trúc log, cập nhật `core/logger.py` và phần đọc thống kê `core/stats.py`.

---

## Giấy phép

Nội bộ team. Không phát hành công khai nếu chưa loại bỏ thông tin nhạy cảm (token, chat_id, dữ liệu cá nhân).
