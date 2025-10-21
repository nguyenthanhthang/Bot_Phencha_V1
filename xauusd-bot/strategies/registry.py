from .multi_tf_trend_live import MultiTFTrendLive
from .m5_scalp_live import M5ScalpLive

# Strategy registry - add your new strategies here
REGISTRY = {
    "multi_tf_trend_d1h4_m15": MultiTFTrendLive,
    "m5_scalp_addon": M5ScalpLive,
}

STRATEGY_REGISTRY = {
    "multi_tf_trend_d1h4_m15": {
        "class": MultiTFTrendLive,
        "params_cls": None
    },
    "m5_scalp_addon": {
        "class": M5ScalpLive,
        "params_cls": None
    }
}

def build(name, cfg, deps):
    cls = REGISTRY.get(name)
    if not cls:
        raise ValueError(f"Unknown strategy: {name}")
    return cls(cfg, deps)


