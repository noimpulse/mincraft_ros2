# Практикум ROS 2

Откройте мир с командами и запустите мост из Studio или в отдельном терминале.

Распакуйте архив примеров и откройте терминал в каталоге `robot_examples`. Для другого пространства имён добавьте, например, `namespace:=/lab/one`.

## Заезд по линии

В игре введите `/rosrobot line`. Программа держит край чёрной полосы по датчику линии и IMU. Для повторного заезда введите `/rosrobot restart`.

```bash
ros2 launch ./follow_line/start.launch.py threshold:=2200 speed:=3.0
```

## Лабиринты

Команда `/rosrobot maze` создаёт три лабиринта. Навигатор следует заданным маршрутам и корректирует курс по энкодерам, IMU и лидару. Для отдельного уровня используйте в игре `/rosrobot maze 2`, а при запуске — `level:=2`.

```bash
ros2 launch ./maze/start.launch.py
```

## Камера и лидар

Этот пример можно запускать параллельно с заездом. Для обработки изображений нужен NumPy. В RViz слой Gold mask показывает выделенные жёлтые пиксели, а топик `lesson/clearance` передаёт расстояние до препятствия впереди.

```bash
ros2 launch ./camera_lidar/start.launch.py
```

## Мост без Studio

Распакуйте `MinecraftRobotBridge-2.4.0.zip` в домашнюю папку Ubuntu 24.04. Для сборки нужны ROS 2 Jazzy Desktop и `ros-dev-tools`.

```bash
cd ~/robot_bridge
sudo apt install python3-pil
bash build.sh
source env.bash
ros2 launch minecraft_robot_bridge robot.launch.py host:=auto namespace:=minecraft_robot
```

Оставьте мост запущенным. Во втором терминале выполните `source ~/robot_bridge/env.bash` и запустите пример.
