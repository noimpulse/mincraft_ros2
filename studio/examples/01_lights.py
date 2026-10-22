"""Фары с подтверждением; моторы остановлены."""
import time
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    robot.lights(True)
    print('Фары включены, свет заметнее ночью', flush=True)
    end = time.monotonic() + 3
    while time.monotonic() < end:
        robot.step(.05)
    robot.lights(False)
    print('Фары выключены', flush=True)
