"""Наблюдение разгона и торможения. Повторите на твёрдом полу, грязи и льду."""
import time
from minecraft_robot_bridge.client import Robot

with Robot() as robot:
    initial = robot.encoders()
    deadline = time.monotonic() + 20
    robot.set_wheels([8., 8., 8., 8.])
    print('Разгон: сравнивайте движение корпуса, IMU и энкодеры.', flush=True)
    cycle = 0
    while time.monotonic() < deadline:
        state = robot.step(.05)
        counts = [n - p for n, p in zip(state['encoder_ticks'], initial)]
        if cycle % 5 == 0:
            print('Отсчёты:', counts, 'рад/с:', state['wheel_velocity'],
                  'ускорение X:', round(state['accel'][0], 3), flush=True)
        cycle += 1
        if state['bumper'] or min(counts) >= 2048:
            break

    # Здесь нет команды "тормозной путь": программа сама отправляет нулевые уставки.
    robot.set_wheels([0., 0., 0., 0.])
    print('Торможение: наблюдайте конечный выбег корпуса.', flush=True)
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        state = robot.step(.05)
        if cycle % 5 == 0:
            print('рад/с:', state['wheel_velocity'], 'IMU X:', round(state['accel'][0], 3), flush=True)
        cycle += 1
    robot.stop()
    print('Оценка пути по колёсам ошибается при пробуксовке. Сравните её с видимым движением.', flush=True)
