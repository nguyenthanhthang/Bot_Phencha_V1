from datetime import datetime
from .base import Strategy, Plan, PlanLeg


class InsideDay(Strategy):
    name = "inside_day"

    def plan(self, now: datetime):
        return None

    def execute(self, now: datetime):
        return None


