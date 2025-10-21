"""
Backtesting Module for XAUUSD Trading Bot
Handles historical data analysis and strategy testing
"""

from .backtest_engine import BacktestEngine
from .data_manager import DataManager
from .performance_analyzer import PerformanceAnalyzer

__all__ = ['BacktestEngine', 'DataManager', 'PerformanceAnalyzer']
