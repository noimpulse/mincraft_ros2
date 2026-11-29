"""Пример своего регулятора положения валов; цели заданы в отсчётах."""
import time
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    origin = robot.encoders()
    targets = [512, 512, 512, 512]  # приращения счётчиков, не метры и не градусы
    integral = [0.] * 4
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        s = robot.step(.05)
        errors = [goal - (n - p) for goal, n, p in zip(targets, s['encoder_ticks'], origin)]
        if s['bumper'] or all(abs(e) < 12 for e in errors):
            break
        integral = [max(-300., min(300., acc + e * .05)) for acc, e in zip(integral, errors)]
        speeds = [max(-3., min(3., .012 * e + .001 * acc)) for e, acc in zip(errors, integral)]
        robot.set_wheels(speeds)
    robot.stop()
    print('Счётчики:', robot.encoders(), flush=True)
