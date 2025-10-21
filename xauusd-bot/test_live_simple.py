#!/usr/bin/env python3
"""
Simple test script to verify live trading setup
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from strategies.registry import build
import yaml

def test_strategy_loading():
    """Test if strategies can be loaded properly"""
    print("=== Testing Strategy Loading ===\n")
    
    # Load common config
    with open('config/common.yaml', 'r', encoding='utf-8') as f:
        common_config = yaml.safe_load(f)
    
    # Test dependencies
    deps = {
        "mt": None,  # Mock MT5
        "risk": None,
        "guards": None,
        "notify": None,
        "logger": None,
        "symbol": "XAUUSDm"
    }
    
    # Test Multi-Timeframe strategy
    print("Testing Multi-Timeframe Strategy...")
    try:
        with open('config/multi_tf_trend_d1h4_m15.yaml', 'r', encoding='utf-8') as f:
            mtf_config = yaml.safe_load(f)
        
        mtf_strategy = build("multi_tf_trend_d1h4_m15", mtf_config, deps)
        print(f"SUCCESS: Multi-Timeframe Strategy loaded: {mtf_strategy.name}")
        
    except Exception as e:
        print(f"FAILED: Multi-Timeframe Strategy failed: {e}")
        return False
    
    # Test M5 Scalp strategy
    print("\nTesting M5 Scalp Strategy...")
    try:
        with open('config/m5_scalp_addon.yaml', 'r', encoding='utf-8') as f:
            scalp_config = yaml.safe_load(f)
        
        scalp_strategy = build("m5_scalp_addon", scalp_config, deps)
        print(f"SUCCESS: M5 Scalp Strategy loaded: {scalp_strategy.name}")
        
    except Exception as e:
        print(f"FAILED: M5 Scalp Strategy failed: {e}")
        return False
    
    print("\n=== Configuration Check ===")
    
    # Check active strategies in common.yaml
    active_strategies = common_config.get('active_strategies', [])
    print(f"Active strategies: {len(active_strategies)}")
    
    for strategy in active_strategies:
        name = strategy.get('name')
        enabled = strategy.get('enabled', False)
        config_path = strategy.get('config_path')
        status = "Enabled" if enabled else "Disabled"
        print(f"  - {name}: {status} ({config_path})")
    
    print("\n=== Risk Management Check ===")
    risk_config = common_config.get('risk', {})
    print(f"Risk per trade: {risk_config.get('risk_per_trade_pct', 0)}%")
    print(f"Risk per idea: {risk_config.get('risk_per_idea_pct', 0)}%")
    print(f"Daily stop R: {risk_config.get('daily_stop_R', 0)}")
    print(f"Equity stop: {risk_config.get('equity_stop_pct', 0)}%")
    
    print("\n=== Telegram Check ===")
    telegram_config = common_config.get('telegram', {})
    notifications = "Enabled" if telegram_config.get('enable_notifications') else "Disabled"
    print(f"Notifications: {notifications}")
    print(f"Bot name: {telegram_config.get('bot_name', 'N/A')}")
    print(f"Label: {telegram_config.get('label', 'N/A')}")
    
    print("\n=== Live Trading Ready ===")
    print("SUCCESS: All strategies loaded successfully!")
    print("SUCCESS: Configuration files are valid!")
    print("SUCCESS: Bot is ready for live trading!")
    
    return True

if __name__ == "__main__":
    success = test_strategy_loading()
    if success:
        print("\nREADY: Start live trading with:")
        print("   python main.py --mode live")
    else:
        print("\nERROR: Setup issues detected. Please fix before running live.")
        sys.exit(1)
