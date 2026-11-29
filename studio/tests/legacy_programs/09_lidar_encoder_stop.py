"""Свой цикл управления моторами: стоп по лидару, бамперу или счётчику."""
import time
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    origin = robot.encoders()
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        s = robot.step(.05)
        front = [x for x in s['scan'][165:196] if x is not None]
        if s['bumper'] or (front and min(front) < 1.):
            break
        if max(abs(n - p) for n, p in zip(s['encoder_ticks'], origin)) >= 1200:
            break
        robot.set_wheels([1.2] * 4)
    robot.stop()
