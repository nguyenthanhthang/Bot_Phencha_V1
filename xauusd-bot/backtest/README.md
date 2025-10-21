# Backtesting System

Hệ thống backtesting cho XAUUSD Trading Bot, cho phép test các strategies với dữ liệu lịch sử.

## Cấu trúc

```
backtest/
├── __init__.py              # Module initialization
├── backtest_engine.py       # Core backtesting engine
├── data_manager.py          # Historical data management
├── performance_analyzer.py  # Performance analysis
├── run_backtest.py         # Main backtest runner
└── README.md               # This file
```

## Tính năng

### 1. Backtest Engine

- **State machine**: Quản lý lifecycle của trades
- **Position sizing**: Tính toán kích thước position dựa trên risk
- **Stop loss/Take profit**: Tự động quản lý SL/TP
- **Commission & Spread**: Mô phỏng chi phí giao dịch thực tế

### 2. Data Manager

- **MT5 Integration**: Kết nối trực tiếp với MetaTrader 5
- **Multi-timeframe**: Hỗ trợ nhiều khung thời gian
- **Data validation**: Kiểm tra chất lượng dữ liệu
- **CSV export/import**: Lưu trữ và tải dữ liệu

### 3. Performance Analyzer

- **Risk metrics**: Sharpe ratio, Sortino ratio, Calmar ratio
- **Drawdown analysis**: Phân tích drawdown và recovery
- **Trade analysis**: Thống kê chi tiết về trades
- **Monthly performance**: Hiệu suất theo tháng
- **Recommendations**: Đề xuất cải thiện

## Cách sử dụng

### 1. Cài đặt MT5

```bash
# Download MT5 từ trang chính thức
# https://www.metatrader5.com/en/download
```

### 2. Export dữ liệu từ MT5

```bash
# Export dữ liệu 30 ngày gần nhất
python scripts/export_mt5_data.py --days 30

# Export dữ liệu theo khoảng thời gian
python scripts/export_mt5_data.py --start-date 2024-01-01 --end-date 2024-12-31
```

### 3. Chạy backtest

```bash
# Test tất cả strategies
python exec/run_backtest.py --strategy all --start-date 2024-01-01 --end-date 2024-12-31

# Test strategy cụ thể
python exec/run_backtest.py --strategy sr_profile --start-date 2024-01-01 --end-date 2024-12-31
```

### 4. Test hệ thống

```bash
# Chạy test để kiểm tra functionality
python test_backtest.py
```

## Configuration

### Backtest Config (`config/backtest.yaml`)

```yaml
# Data settings
data:
  symbol: "XAUUSDm"
  timezone: "Asia/Ho_Chi_Minh"
  timeframes: ["M5", "M15", "H1", "H4", "D1"]

# Backtest settings
backtest:
  initial_capital: 10000
  commission: 0.0
  spread: 0.5

# Risk management
risk:
  max_position_size: 0.1
  max_daily_risk: 2.0
  max_drawdown_limit: 20
```

## Kết quả

### 1. Trade Logs

- **CSV files**: Chi tiết từng trade
- **Entry/Exit**: Thời gian, giá, lý do đóng
- **P&L**: Lãi/lỗ của từng trade
- **Duration**: Thời gian giữ position

### 2. Equity Curve

- **Equity progression**: Biểu đồ equity theo thời gian
- **Drawdown periods**: Các giai đoạn drawdown
- **Recovery analysis**: Phân tích khả năng phục hồi

### 3. Performance Report

- **Basic metrics**: Win rate, profit factor, Sharpe ratio
- **Risk metrics**: Max drawdown, consecutive losses
- **Monthly analysis**: Hiệu suất theo tháng
- **Recommendations**: Đề xuất cải thiện

## Metrics được tính toán

### Basic Metrics

- **Total Trades**: Tổng số trades
- **Win Rate**: Tỷ lệ thắng (%)
- **Total P&L**: Tổng lãi/lỗ
- **Profit Factor**: Tỷ lệ lãi/lỗ
- **Sharpe Ratio**: Tỷ lệ risk-adjusted return

### Risk Metrics

- **Max Drawdown**: Drawdown tối đa
- **Max Consecutive Losses**: Số lần thua liên tiếp tối đa
- **Recovery Factor**: Khả năng phục hồi
- **VaR (95%, 99%)**: Value at Risk

### Trade Analysis

- **Average Duration**: Thời gian trung bình
- **Best/Worst Trade**: Trade tốt nhất/tệ nhất
- **Exit Reasons**: Lý do đóng position
- **Size Analysis**: Phân tích kích thước position

## Lưu ý

1. **Data Quality**: Đảm bảo dữ liệu lịch sử đầy đủ và chính xác
2. **Overfitting**: Tránh overfitting khi optimize parameters
3. **Out-of-sample**: Test trên dữ liệu ngoài mẫu
4. **Transaction Costs**: Tính toán đầy đủ chi phí giao dịch
5. **Slippage**: Xem xét slippage trong thực tế

## Troubleshooting

### Lỗi thường gặp

1. **MT5 Connection Failed**

   - Kiểm tra MT5 đã được cài đặt
   - Đảm bảo account đã login
   - Kiểm tra symbol có sẵn

2. **No Historical Data**

   - Kiểm tra date range
   - Đảm bảo symbol đúng
   - Kiểm tra timezone

3. **Strategy Not Found**
   - Kiểm tra strategy name
   - Đảm bảo strategy class tồn tại
   - Kiểm tra import paths

### Debug Mode

```bash
# Chạy với debug logging
python exec/run_backtest.py --strategy sr_profile --start-date 2024-01-01 --end-date 2024-01-31
```

## Mở rộng

### Thêm Strategy mới

1. Tạo strategy class trong `strategies/`
2. Implement methods: `plan()`, `execute()`
3. Thêm config file trong `config/`
4. Update `run_backtest.py`

### Custom Metrics

1. Thêm metric trong `performance_analyzer.py`
2. Update `analyze_performance()` method
3. Thêm vào report template

### Visualization

1. Thêm matplotlib charts
2. Equity curve visualization
3. Drawdown charts
4. Trade distribution plots
