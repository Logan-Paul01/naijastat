from dataclasses import dataclass


@dataclass(frozen=True)
class Observation:
    period: str       # YYYY-MM
    level: str        # 'national' | 'zone' | 'state_extreme' | 'national_petrol' | 'state_petrol' | 'zone_petrol'
    geography: str    # 'NIGERIA', a zone, or a state name
    item: str         # 'Tomatoes, fresh' or 'Premium Motor Spirit (petrol), per litre'
    measure: str      # 'avg' | 'max' | 'min'
    price: float      # naira
