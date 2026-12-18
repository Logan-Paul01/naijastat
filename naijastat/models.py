from dataclasses import dataclass


@dataclass(frozen=True)
class Observation:
    period: str       # YYYY-MM
    level: str        # 'national' | 'zone' | 'state_extreme' | 'national_petrol' | 'state_petrol' | 'zone_petrol' | 'national_cpi'
    geography: str    # 'NIGERIA', a zone, or a state name
    item: str         # 'Tomatoes, fresh', 'Premium Motor Spirit (petrol), per litre', 'CPI headline (all items, 2024=100)'...
    measure: str      # 'avg' | 'max' | 'min' | 'index' | 'index_12m_avg' | 'mom' | 'yoy' | 'yoy_12m_avg'
    price: float      # naira for prices, index points (2024=100) or percent for CPI measures
