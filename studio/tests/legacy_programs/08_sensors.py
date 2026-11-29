"""Только измерения датчиков: никаких имён материалов и точных координат мира."""
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    for _ in range(40):
        s = robot.step(.2)
        print('Энкодеры:', s['encoder_ticks'], flush=True)
        print('Темнота 0..4095:', s['line_darkness'], 'Бампер:', s['bumper'], flush=True)
        print('Спереди:', s['front_range'], 'Гироскоп:', s['angular_velocity'], flush=True)
