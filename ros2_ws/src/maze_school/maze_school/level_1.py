"""Первый мост и правый поворот. Длины заданы по центрам коридоров в метрах."""
from .steering import Leg

ROUTE = [
    Leg('east', 21, bridge=True),
    Leg('south', 18),
]
