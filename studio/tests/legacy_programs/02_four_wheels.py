"""Четыре разные скорости; критерий остановки — показания энкодеров."""
import time
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    start = robot.encoders()
    deadline = time.monotonic() + 15
    robot.set_wheels([2., 4., 2.5, 4.5])  # FL, FR, RL, RR, рад/с
    while time.monotonic() < deadline:
        s = robot.step(.05)
        if s['bumper'] or min(abs(n - p) for n, p in zip(s['encoder_ticks'], start)) >= 512:
            break
    robot.stop()
    print('Энкодеры:', robot.encoders(), flush=True)
