from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Dict, Literal, Optional

Side = Literal["buy", "sell"]
OrderType = Literal["LIMIT", "MARKET", "STOP"]


@dataclass
class PlanLeg:
    type: OrderType
    price: float
    risk_pct: float


@dataclass
class Plan:
    symbol: str
    side: Side
    legs: List[PlanLeg]
    shared_sl: float
    tp: Dict[str, float]
    meta: Dict = None


class Strategy(ABC):
    name: str

    def __init__(self, cfg: dict, deps: dict):
        self.cfg, self.deps = cfg, deps

    @abstractmethod
    def plan(self, now) -> Optional[Plan]:
        ...

    @abstractmethod
    def execute(self, now) -> None:
        ...


