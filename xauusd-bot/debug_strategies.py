# debug_strategies.py
import json
import pandas as pd
import sys
from strategies.registry import STRATEGY_REGISTRY

def load_df(path):
    """Load and prepare DataFrame from CSV file"""
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    tcol = [c for c in df.columns if "time" in c or "date" in c or "datetime" in c]
    tcol = tcol[0] if tcol else df.columns[0]
    df[tcol] = pd.to_datetime(df[tcol], errors="coerce")
    return df.dropna(subset=[tcol]).sort_values(tcol).set_index(tcol)

def run_preset(preset_path):
    """Run strategy backtest from preset configuration"""
    cfg = json.load(open(preset_path, "r", encoding="utf-8"))
    sname = cfg["strategy"]
    strat_cls = STRATEGY_REGISTRY[sname]["class"]
    params_cls = STRATEGY_REGISTRY[sname]["params_cls"]
    strat = strat_cls(params_cls(**cfg["params"]))

    data_cfg = cfg["data"]
    df_dict = {}
    for k, path in data_cfg.items():
        print(f"Loading {k} data from {path}...")
        df_dict[k] = load_df(path)

    print(f"Running {cfg['name']} strategy...")
    trades_df, signals_df = strat.backtest(df_dict, export_signals=True)
    
    if "export" in cfg:
        if len(trades_df): 
            trades_df.to_csv(cfg["export"]["trades_csv"], index=False)
            print(f"Trades saved to {cfg['export']['trades_csv']}")
        if len(signals_df): 
            signals_df.to_csv(cfg["export"]["signals_csv"], index=False)
            print(f"Signals saved to {cfg['export']['signals_csv']}")
    
    print(f"{cfg['name']} DONE")
    print(f"Total trades: {len(trades_df)}")
    if len(trades_df) > 0:
        print(f"Win rate: {(trades_df['Return %'] > 0).mean():.2%}")
        print(f"Avg return: {trades_df['Return %'].mean():.2f}%")
    
    return trades_df, signals_df

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python debug_strategies.py <preset_config.json>")
        print("Available presets:")
        print("  configs/multi_tf_trend_2025.json")
        print("  configs/m5_scalp_peak003.json")
        sys.exit(1)
    
    preset_path = sys.argv[1]
    try:
        trades_df, signals_df = run_preset(preset_path)
    except Exception as e:
        print(f"Error running preset: {e}")
        sys.exit(1)
