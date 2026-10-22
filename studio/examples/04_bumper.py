"""Наблюдение датчика столкновения без движения."""
import time
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    end = time.monotonic() + 15
    previous = None
    while time.monotonic() < end:
        value = robot.step(.05)['bumper']
        if value != previous:
            print('Бампер:', value, flush=True)
            previous = value
