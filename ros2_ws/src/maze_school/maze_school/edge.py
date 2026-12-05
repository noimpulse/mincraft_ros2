"""Регулятор левого края полосы. Один датчик смотрит вниз перед осью колёс."""
import math


def steering(darkness, heading_error, yaw_rate, threshold=2200, speed=3.0):
    # На чёрном уходим влево, на белом вправо. IMU ограничивает угол поиска.
    offset = .62 if darkness >= threshold else -.62
    error = math.atan2(math.sin(heading_error+offset), math.cos(heading_error+offset))
    limit = .88*speed
    turn = max(-limit, min(limit, 5.*error-1.1*yaw_rate))
    return [speed-turn, speed+turn]*2
