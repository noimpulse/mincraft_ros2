"""Регулятор четырёх колёс. Все расстояния в метрах, углы в радианах."""
from dataclasses import dataclass
import math
from statistics import median

HEADINGS = dict(east=0., south=-math.pi/2, west=math.pi, north=math.pi/2)
METRES_PER_TICK = 2*math.pi*.20/1024
STOP = [0.]*4


@dataclass(frozen=True)
class Leg:
    direction: str
    length: float
    bridge: bool = False


def wrap(angle):
    return math.atan2(math.sin(angle), math.cos(angle))


def clamp(value, limit):
    return max(-limit, min(limit, value))


def sector(scan, centre):
    # Нулевой луч смотрит назад, луч 180 смотрит вперёд.
    hits = [scan[(centre+i)%360] for i in range(-2,3)]
    valid = [r for r in hits if math.isfinite(r) and r > 0]
    return median(valid) if valid else math.inf


def centre_error(scan):
    left, right = sector(scan,270), sector(scan,90)
    # Отбрасываем открытые боковые проходы. Ширина коридора 3 м.
    errors = []
    if left < 2.25:
        errors.append(left-1.5)
    if right < 2.25:
        errors.append(1.5-right)
    return sum(errors)/len(errors) if errors else 0.
