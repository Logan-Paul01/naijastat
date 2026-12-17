from dataclasses import dataclass


@dataclass(frozen=True)
class Observation:
    period: str       # YYYY-MM
    level: str        # 'national' | 'zone' | 'state_extreme'
    geography: str    # 'NIGERIA', a zone, or a state name
    item: str         # 'Tomatoes, fresh'
    measure: str      # 'avg' | 'max' | 'min'
    price: float      # naira
