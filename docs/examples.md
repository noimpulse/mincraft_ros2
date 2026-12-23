# Примеры ROS 2

Запустите мост в Studio. Откройте терминал ROS 2 в папке нужного примера и выполните

```bash
ros2 launch ./start.launch.py
```

| Папка | Команда в Minecraft | Что делает программа |
|---|---|---|
| `follow_line` | `/rosrobot line` | Ведёт робота по краю полосы |
| `maze` | `/rosrobot maze` | Проходит три лабиринта подряд |
| `camera_lidar` | `/rosrobot spawn` | Выделяет цвет финиша и измеряет расстояние до препятствия. Нужен `python3-numpy` |
| `observe` | `/rosrobot spawn` | Выводит число кадров, сканов и точек |
| `encoders` | `/rosrobot spawn` | Останавливает колёса по показаниям энкодеров. Нужна свободная площадка |

Уже созданного робота можно выбрать командой `/rosrobot select`. Запускайте только одну программу управления движением. Для остановки нажмите Ctrl+C.

## Параметры

Из папки `robot_examples` можно запустить любой пример по относительному пути. Выберите одну команду.

```bash
ros2 launch ./encoders/start.launch.py ticks:=512 speed:=2.0
ros2 launch ./follow_line/start.launch.py threshold:=2200 speed:=3.0
ros2 launch ./maze/start.launch.py level:=2
```

Скорость задаётся в рад/с. Для второго уровня введите в игре `/rosrobot maze 2`.

По умолчанию используется `/minecraft_robot`. Для другого имени добавьте к команде, например, `namespace:=/lab/robot1`. Все параметры примера можно посмотреть из его папки командой `ros2 launch ./start.launch.py --show-args`.
