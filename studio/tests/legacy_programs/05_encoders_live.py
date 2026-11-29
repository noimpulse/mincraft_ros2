"""Наблюдать счётчики и измеренные скорости четырёх валов."""
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    for _ in range(60):
        s = robot.step(.1)
        print('Отсчёты:', s['encoder_ticks'], 'рад/с:', s['wheel_velocity'], flush=True)
