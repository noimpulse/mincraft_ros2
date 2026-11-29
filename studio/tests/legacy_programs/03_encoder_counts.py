"""Самостоятельная остановка каждого мотора после 1024 отсчётов."""
import time
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    start = robot.encoders()
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        s = robot.step(.05)
        delta = [n - p for n, p in zip(s['encoder_ticks'], start)]
        speeds = [2. if n < 1024 else 0. for n in delta]
        if s['bumper'] or all(v == 0 for v in speeds):
            break
        robot.set_wheels(speeds)
    robot.stop()
    print('Отсчёты:', robot.encoders(), flush=True)
