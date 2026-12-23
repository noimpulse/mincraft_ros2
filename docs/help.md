# ROS 2 Jazzy. Справочник робота

## Подключение

В открытом мире Minecraft введите `/rosrobot spawn` или `/rosrobot line`. В Studio запустите мост на вкладке «Подключение» и оставьте окно открытым. Мост публикует данные игры в ROS 2.

## Терминал Ubuntu

Нажмите «Установить ROS 2 в систему» и откройте новое окно Bash. В текущем окне выполните `source /opt/ros/jazzy/setup.bash`.

## Рабочая область

Эти команды подключают рабочую область Studio и выводят список узлов и топиков.

```bash
source ~/.local/share/minecraft-robot-studio/workspace/robot_env.bash
ros2 node list
ros2 topic list -t
```

Скрипт подключает Jazzy и рабочую область моста. Для своей рабочей области используйте её `install/local_setup.bash`.

У всех процессов на машине должны совпадать ROS_DOMAIN_ID и настройки обнаружения. Для стандартной конфигурации Studio используются ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST и FASTDDS_BUILTIN_TRANSPORTS=UDPv4.

## Мост и адрес Minecraft

Для запуска моста без Studio подключите окружение пакета minecraft_robot_bridge и выполните команду

```bash
ros2 launch minecraft_robot_bridge robot.launch.py host:=auto port:=8765 namespace:=minecraft_robot
```

`host:=auto` подходит для игры на этом же компьютере, в том числе через WSL. Для игры на другом компьютере укажите его локальный адрес, например `host:=192.168.1.50`. Подключайте один мост на мир в доверенной сети.

Порт по умолчанию — 8765. Параметр `namespace` задаёт префикс топиков, `camera_lossless:=true` включает PNG.

## Пространство имён

Используйте в ноде относительные имена. При пространстве имён `/lab/robot1` топик `scan` доступен как `/lab/robot1/scan`. Задайте одинаковое имя в мосте и программе. В игре нужного робота выбирает `/rosrobot select`. Для примера из ZIP выполните `ros2 launch ./start.launch.py namespace:=/lab/robot1` из его папки.

```bash
python3 my_node.py --ros-args -r __ns:=/lab/robot1
```

## Четыре мотора

Топик wheel_commands принимает std_msgs/msg/Float64MultiArray. Поле data содержит ровно четыре конечных числа в рад/с. Сначала идут передние колёса, затем задние. В каждой паре первым идёт левое колесо.

Положительная скорость вращает колесо вперёд. Отрицательная включает задний ход. Предел каждого привода составляет ±20 рад/с. Скорость 5 рад/с при радиусе 0,20 м соответствует 1 м/с без скольжения.

Передавайте команды каждые 0,05 с из одного узла. Через 0,5 с без команд мост задаёт нулевую скорость. Из-за инерции робот останавливается постепенно.

Поворот влево на свободном участке. Для остановки отправки нажмите Ctrl+C.

```bash
ros2 topic pub -r 20 /minecraft_robot/wheel_commands std_msgs/msg/Float64MultiArray "{data: [2.0, 3.0, 2.0, 3.0]}"
```

## Один мотор и остановка

Каждый из четырёх топиков принимает std_msgs/msg/Float64 с полем data в рад/с. Таймер обновления отдельный для каждого мотора.

В имени топика `wheels/<колесо>/command` укажите одно из четырёх колёс — `front_left`, `front_right`, `rear_left`, `rear_right`.

```bash
ros2 topic pub -r 20 /minecraft_robot/wheels/front_left/command std_msgs/msg/Float64 "{data: 2.0}"
```

Для остановки нажмите Ctrl+C и задайте нулевую скорость всем четырём моторам.

```bash
ros2 topic pub --once /minecraft_robot/wheel_commands std_msgs/msg/Float64MultiArray "{data: [0.0, 0.0, 0.0, 0.0]}"
```

## Линейная и угловая скорость

cmd_vel принимает geometry_msgs/msg/Twist. linear.x задаёт движение вперёд в м/с, angular.z задаёт поворот в рад/с. Положительный поворот направлен влево. Остальные компоненты мост игнорирует.

Для колеи 0,84 м и радиуса 0,20 м мост рассчитывает левую скорость как (v − 0,42ω) / 0,20, правую как (v + 0,42ω) / 0,20. Если превышен предел, обе скорости пропорционально уменьшаются. Скольжение меняет реальный радиус поворота.

```bash
ros2 topic pub -r 20 /minecraft_robot/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.3}, angular: {z: 0.2}}"
```

## Чтение энкодеров в Python

Сохраните как `read_ticks.py`. При каждом сообщении узел выводит четыре счётчика энкодеров.

```python
import rclpy
from rclpy.node import Node
from std_msgs.msg import Int64MultiArray

class Reader(Node):
    def __init__(self):
        super().__init__('reader')
        self.create_subscription(Int64MultiArray, 'encoder_ticks', self.read, 1)

    def read(self, message):
        self.get_logger().info(str(list(message.data)))

rclpy.init()
node = Reader()
try:
    rclpy.spin(node)
except KeyboardInterrupt:
    pass
finally:
    node.destroy_node()
    rclpy.try_shutdown()
```

```bash
python3 read_ticks.py --ros-args -r __ns:=/minecraft_robot
```

## Энкодеры и одометрия

- encoder_ticks (std_msgs/msg/Int64MultiArray) — четыре счётчика в порядке моторов. На оборот приходится 1024 отсчёта. При движении назад значения уменьшаются.
- joint_states (sensor_msgs/msg/JointState) — углы в радианах и скорости в рад/с.
- odom (nav_msgs/msg/Odometry) — положение, ориентация и скорость по энкодерам и IMU.

Запишите начальное значение N₀. Путь колеса в метрах равен (N − N₀) × 2π × 0,20 / 1024. При пробуксовке корпус проедет меньше. В начале каждой попытки заново считайте N₀.

## Датчик линии и бампер

Датчик линии смотрит вниз по центру переднего бампера. В системе base_link он находится на 0,70 м впереди центра и на 0,13 м над полом.

line_sensor (std_msgs/msg/Int32) возвращает число от 0 до 4095. Чем темнее поверхность, тем больше число. Значение −1 означает, что под датчиком нет поверхности.

```bash
ros2 topic echo /minecraft_robot/line_sensor
```

bumper (std_msgs/msg/Bool) после удара о препятствие удерживает true около 0,25 с. Для остановки прекратите движение и отправьте четыре нуля.

## Фары и дальномер

headlights/command • std_msgs/msg/Bool. true включает свет, false выключает. Текущее состояние приходит в headlights/state того же типа. Мост поддерживает команду при активной связи.

```bash
ros2 topic pub --once /minecraft_robot/headlights/command std_msgs/msg/Bool "{data: true}"
```

front_range • sensor_msgs/msg/Range. Поле range содержит расстояние перед роботом до 4 м. При отсутствии попадания приходит положительная бесконечность. Используйте профиль Sensor Data.

## Лидар и облако точек

points (sensor_msgs/msg/PointCloud2) содержит до 8192 точек в системе laser_link. Обзор по горизонтали 360°, по вертикали от −45° до +35°. Дальность до 16 м. Координаты в метрах, X направлен вперёд, Y влево, Z вверх. Лучи учитывают блоки и мобов.

В Studio можно вращать облако мышью или выбрать «Срез сверху». Для быстрого просмотра Studio рисует до 2048 точек. Полный скан доступен в RViz.

scan (sensor_msgs/msg/LaserScan) — 360 расстояний в горизонтальной плоскости. В массиве ranges индекс 180 соответствует направлению вперёд, 90 — вправо, 270 — влево. Пустой луч даёт inf.

```python
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import PointCloud2

self.create_subscription(PointCloud2, 'points', self.cloud, qos_profile_sensor_data)
```

## Камера

Камера работает, пока есть подписчик. Для изображения из игры владелец мира или оператор с модом должен находиться рядом с роботом.

- camera/image_raw (sensor_msgs/msg/Image) — RGB8. Поле step задаёт число байт в строке.
- camera/image_raw/compressed (sensor_msgs/msg/CompressedImage) — JPEG до 10 кадров/с или PNG до 2 кадров/с.
- camera/camera_info (sensor_msgs/msg/CameraInfo) — параметры проекции.
- camera/source (std_msgs/msg/String) — minecraft для кадра из игры до 1920 × 1080 или server_fallback для серверного вида 128 × 72.

Чтобы включить PNG, выполните команду ниже. Для JPEG замените true на false.

```bash
ros2 param set /minecraft_robot/bridge camera_lossless true
```

## IMU и время

imu (sensor_msgs/msg/Imu) передаёт ориентацию в виде кватерниона, угловую скорость в рад/с и ускорение в м/с². На ровном полу в покое ускорение по Z около 9,81 м/с².

Топик /clock передаёт игровое время. Для работы по нему задайте use_sim_time:=true. На паузе это время останавливается.

В RViz выберите odom в поле Fixed Frame. Топики /tf и /tf_static связывают корпус, колёса и датчики.

## Трассы и финиш

- course/type (std_msgs/msg/String) — free, maze или line.
- course/level (std_msgs/msg/Int32) — уровень от 1 до 3. Вне лабиринта приходит 0.
- course/state (std_msgs/msg/Int64MultiArray) — уровень, номер попытки и флаг завершения.
- course/complete (std_msgs/msg/Bool) — true после финиша на линии или в последнем лабиринте.

Для линии выполните `/rosrobot line`, для лабиринта — `/rosrobot maze`. Команда `/rosrobot restart` возвращает робота на старт.

## Профили QoS

Для points, scan, imu, front_range, изображений, CameraInfo и telemetry используйте qos_profile_sensor_data. В RViz выберите Best Effort. Для команд, энкодеров, бампера и состояния трассы подходит Reliable с очередью 1.

status • std_msgs/msg/String с состоянием TCP. telemetry • std_msgs/msg/String со сводкой JSON без пикселей и облака. command и command_result используются Python-клиентом для подтверждаемых команд.

```bash
ros2 node info /minecraft_robot/bridge
ros2 topic info /minecraft_robot/points -v
ros2 topic hz /minecraft_robot/points
ros2 topic echo /minecraft_robot/imu --qos-reliability best_effort
ros2 topic echo /minecraft_robot/status
```

## Свой пакет ROS 2

Создайте и соберите пакет Python в отдельной рабочей области.

```bash
source ~/.local/share/minecraft-robot-studio/workspace/robot_env.bash
mkdir -p ~/my_robot_ws/src
cd ~/my_robot_ws/src
ros2 pkg create my_driver --build-type ament_python --node-name driver --dependencies rclpy std_msgs sensor_msgs geometry_msgs
cd ..
colcon build --symlink-install
source install/local_setup.bash
ros2 run my_driver driver --ros-args -r __ns:=/minecraft_robot
```

Код узла находится в `src/my_driver/my_driver/driver.py`. После добавления модулей или точек входа повторите сборку.
