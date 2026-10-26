"""Один датчик: пример своего регулятора по границе светлого и тёмного."""
import time
from minecraft_robot_bridge.client import Robot

# Измерьте свой пол примером 10 и самостоятельно задайте значения калибровки.
LIGHT = 700
DARK = 3900
TARGET = (LIGHT + DARK) / 2
KP = .0005

with Robot() as robot:
    robot.require('line_darkness')
    origin = robot.encoders()
    deadline = time.monotonic() + 15
    # Поставьте датчик над границей дорожки. Знак коррекции зависит от выбранного края.
    while time.monotonic() < deadline:
        s = robot.step(.05)
        raw = s['line_darkness']
        if raw is None or s['bumper']:
            break
        if max(abs(n - p) for n, p in zip(s['encoder_ticks'], origin)) >= 1800:
            break
        correction = max(-.8, min(.8, KP * (raw - TARGET)))
        robot.set_wheels([1.2 - correction, 1.2 + correction, 1.2 - correction, 1.2 + correction])
    robot.stop()
