"""Один датчик: сырое число темноты от 0 до 4095, больше — темнее."""
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    robot.require('line_darkness')
    for _ in range(60):
        raw = robot.step(.1)['line_darkness']
        print('Нет поверхности' if raw is None else f'Темнота: {raw} / 4095', flush=True)
