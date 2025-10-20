from datetime import datetime
from .base import Strategy, Plan, PlanLeg


class LondonORB(Strategy):
    name = "london_orb"

    def __init__(self, cfg, deps):
        super().__init__(cfg, deps)
        self.symbol = cfg.get('symbol', 'XAUUSDm')
        self.magic = cfg.get('magic', 271101)
        self.risk_per_trade = cfg.get('risk_per_trade', 0.35)
        self.max_positions = cfg.get('max_positions', 2)
        self.cooldown_sec = cfg.get('cooldown_sec', 300)
        self._last_signal_time = 0

    def plan(self, now: datetime):
        # Placeholder: return None to indicate no plan
        return None

    def execute(self, now: datetime):
        # Placeholder execution
        return None


