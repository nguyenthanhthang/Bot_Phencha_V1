from datetime import datetime
from .base import Strategy, Plan, PlanLeg


class InsideDay(Strategy):
    name = "inside_day"

    def __init__(self, cfg, deps):
        super().__init__(cfg, deps)
        self.symbol = cfg.get('symbol', 'XAUUSDm')
        self.magic = cfg.get('magic', 271102)
        self.risk_per_trade = cfg.get('risk_per_trade', 0.30)
        self.max_positions = cfg.get('max_positions', 1)
        self.cooldown_sec = cfg.get('cooldown_sec', 600)
        self._last_signal_time = 0

    def plan(self, now: datetime):
        return None

    def execute(self, now: datetime):
        return None


