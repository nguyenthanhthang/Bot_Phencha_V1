from datetime import datetime
from .base import Strategy, Plan, PlanLeg


class LondonORB(Strategy):
    name = "london_orb"

    def plan(self, now: datetime):
        # Placeholder: return None to indicate no plan
        return None

    def execute(self, now: datetime):
        # Placeholder execution
        return None


