"""Плавное изменение скорости моторов с наблюдением энкодеров."""
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    start = robot.encoders()
    for step in range(80):
        speed = min(3., step * .08) if step < 40 else max(0., (80 - step) * .075)
        robot.set_wheels([speed] * 4)
        s = robot.step(.05)
        if s['bumper'] or max(abs(n - p) for n, p in zip(s['encoder_ticks'], start)) >= 1500:
            break
    robot.stop()
