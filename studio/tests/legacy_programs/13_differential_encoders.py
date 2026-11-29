"""Противоположные скорости бортов; остановка по счётчикам, угол не задаётся."""
import time
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    origin = robot.encoders()
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        s = robot.step(.05)
        delta = [abs(n - p) for n, p in zip(s['encoder_ticks'], origin)]
        if s['bumper'] or min(delta) >= 512:
            break
        robot.set_wheels([-2., 2., -2., 2.])
    robot.stop()
    print('Изменения счётчиков:', [n - p for n, p in zip(robot.encoders(), origin)], flush=True)
