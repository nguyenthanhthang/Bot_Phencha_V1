from datetime import datetime
from .base import Strategy, Plan, PlanLeg


class SRProfile(Strategy):
    name = "sr_profile"

    def plan(self, now: datetime):
        # TODO: migrate logic from exec/run_live.py into here
        return None

    def execute(self, now: datetime):
        # TODO: place/modify/cancel orders using deps["mt"], deps["risk"], etc.
        return None


