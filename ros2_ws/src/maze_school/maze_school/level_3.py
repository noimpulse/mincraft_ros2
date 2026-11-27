"""На последнем участке есть второй подъём и спуск перед золотой площадкой."""
from .steering import Leg

ROUTE = [
    Leg('east', 21, bridge=True),
    Leg('south', 6),
    Leg('west', 18),
    Leg('south', 12),
    Leg('east', 27, bridge=True),
]
