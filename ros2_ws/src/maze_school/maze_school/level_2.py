"""После спуска проезжаем ответвление и поворачиваем у торцевой стены."""
from .steering import Leg

ROUTE = [
    Leg('east', 21, bridge=True),
    Leg('south', 12),
    Leg('west', 18),
    Leg('south', 12),
]
