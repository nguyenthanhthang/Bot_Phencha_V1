from .london_orb import LondonORB
from .inside_day import InsideDay
from .sr_profile import SRProfile

REGISTRY = {
  "london_orb": LondonORB,
  "inside_day": InsideDay,
  "sr_profile": SRProfile,
}

def build(name, cfg, deps):
    cls = REGISTRY.get(name)
    if not cls:
        raise ValueError(f"Unknown strategy: {name}")
    return cls(cfg, deps)


