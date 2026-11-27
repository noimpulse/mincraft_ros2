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


class Controller:
    def __init__(self, route):
        self.route = route
        self.index = 0
        self.start = None
        self.settle = 0
        self.finished = False

    def update(self, counts, yaw, yaw_rate, pitch, scan):
        if self.finished:
            return STOP
        leg = self.route[self.index]
        error = wrap(HEADINGS[leg.direction]-yaw)
        if self.settle:
            self.settle -= 1
            return STOP
        if self.start is None:
            # Разворот на месте. Гироскоп помогает начать торможение до цели.
            if abs(error) > .055 or abs(yaw_rate) > .16:
                turn = clamp(9*error-1.7*yaw_rate, 4.)
                return [-turn, turn, -turn, turn]
            self.start = sum(counts)/4

        travel = (sum(counts)/4-self.start)*METRES_PER_TICK
        front = sector(scan,180)
        # На спуске луч может попасть в пол. Торец ищем ближе к концу участка.
        approaching = travel > leg.length*.65 and abs(pitch) < .07
        remaining = front-1.64 if approaching else math.inf
        if remaining <= .10:
            if self.index+1 == len(self.route):
                self.finished = True
            else:
                self.index += 1
                self.start = None
                self.settle = 5
            return STOP
        if travel > leg.length+4:
            raise RuntimeError('Не найдена торцевая стена. Проверьте старт и скан.')
        speed = 4.5 if leg.bridge else 5.
        speed = min(speed, max(1.1, 4*remaining))
        desired = error + clamp(.65*centre_error(scan), .24)
        turn = clamp(5*desired-.75*yaw_rate, 2.5)
        return [speed-turn, speed+turn]*2
