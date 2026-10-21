"""Моя программа: команды моторов и показания энкодеров."""
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    for cycle in range(100):
        state = robot.step(.05)
        if state['bumper']:
            break
        # Скорости четырёх валов, рад/с. Здесь пишите свой регулятор.
        robot.set_wheels([0., 0., 0., 0.])
        print('Энкодеры:', state['encoder_ticks'], 'Темнота:', state['line_darkness'], flush=True)
    robot.stop()
