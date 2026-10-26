"""Каждый мотор отдельно: свой цикл до приращения 256 отсчётов."""
import time
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    for index in range(4):
        origin = robot.encoders()[index]
        deadline = time.monotonic() + 5
        robot.set_wheel(index, 2.)
        while time.monotonic() < deadline:
            s = robot.step(.05)
            if s['bumper'] or abs(s['encoder_ticks'][index] - origin) >= 256:
                break
        robot.stop()
        print('Мотор', index, 'счётчик', robot.encoders()[index], flush=True)
