# ROS 2 Jazzy. Справочник робота

## Подключение

В открытом мире Minecraft введите `/rosrobot spawn` или `/rosrobot line`. В Studio запустите мост на вкладке «Подключение» и оставьте окно открытым. Мост публикует данные игры в ROS 2.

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

Используйте в ноде относительные имена. При пространстве имён `/lab/robot1` топик `scan` доступен как `/lab/robot1/scan`. Задайте одинаковое имя в мосте и программе. В игре нужного робота выбирает `/rosrobot select`.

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

encoder_ticks • std_msgs/msg/Int64MultiArray. Четыре накопленных счётчика в порядке моторов. При движении назад показания уменьшаются. За оборот приходит 1024 отсчёта.

Сохраните начальное значение N0. Путь качения одного колеса в метрах равен (N − N0) × 2π × 0,20 / 1024. При буксовании корпус проезжает меньше. После переноса на новый уровень снова снимите начальные значения.

joint_states • sensor_msgs/msg/JointState. name содержит имена шарниров, position углы в радианах, velocity скорости в рад/с.

odom • nav_msgs/msg/Odometry. pose.pose содержит оценку положения и ориентации, twist.twist — скорость. Мост оценивает путь и курс по колёсам, наклон по IMU. При пробуксовке оценка пути расходится с фактическим перемещением. При смене робота или попытки начало отсчёта обновляется.

## Датчик линии и бампер

line_sensor • std_msgs/msg/Int32. Единственный нижний датчик расположен на 0,30 м впереди центра. data от 0 до 4095. Светлое покрытие даёт малое число, тёмное — большое. Значение −1 означает отсутствие поверхности. Проверяйте его до сравнения с порогом. Для своего покрытия измерьте оба цвета и выберите порог между ними.

bumper • std_msgs/msg/Bool. true означает горизонтальное столкновение. Сигнал удерживается около 0,25 с. Для остановки запомните факт удара в своей программе и отправьте нули.

```bash
ros2 topic echo /minecraft_robot/line_sensor
```

## Фары и дальномер

headlights/command • std_msgs/msg/Bool. true включает свет, false выключает. Текущее состояние приходит в headlights/state того же типа. Мост поддерживает команду при активной связи.

```bash
ros2 topic pub --once /minecraft_robot/headlights/command std_msgs/msg/Bool "{data: true}"
```

front_range • sensor_msgs/msg/Range. Поле range содержит расстояние перед роботом до 4 м. При отсутствии попадания приходит положительная бесконечность. Используйте профиль Sensor Data.

## Лидар и облако точек

points • sensor_msgs/msg/PointCloud2 в laser_link. Девять слоёв от −20° до +20°, азимут через 1°, дальность до 16 м. В одном скане до 3240 попаданий. Поля x, y, z имеют тип FLOAT32 и измеряются в метрах. X направлен вперёд, Y влево, Z вверх. Лучи учитывают блоки и хитбоксы живых сущностей. Пустые возвраты пропускаются.

scan • sensor_msgs/msg/LaserScan. Центральный слой из 360 дальностей. ranges[180] смотрит вперёд, [270] влево, [90] вправо. Для пустого луча приходит inf. Угол луча i равен angle_min + i × angle_increment.

```python
from sensor_msgs.msg import PointCloud2
from rclpy.qos import qos_profile_sensor_data

self.create_subscription(PointCloud2, 'points', self.cloud, qos_profile_sensor_data)
```

Пример разбора массива с учётом смещений полей и размера строки находится в maze_school/maze_school/perception.py.

## Камера

camera/image_raw • sensor_msgs/msg/Image. Цвет RGB8. width и height задают размер, step задаёт число байт в строке. header.stamp содержит время кадра.

camera/image_raw/compressed • sensor_msgs/msg/CompressedImage. Исходный JPEG игрового рендера или PNG без потерь. camera/camera_info • sensor_msgs/msg/CameraInfo. Матрицы k и p описывают проекцию. В camera_optical_frame ось Z смотрит вперёд, X вправо, Y вниз.

camera/source • std_msgs/msg/String. minecraft означает рендер игрового клиента до 1920 × 1080. server_fallback означает упрощённый вид 128 × 72, доступный в image_raw. Для игрового качества нужен владелец мира или оператор с модом рядом с роботом. Съёмка включается при подписке.

```bash
ros2 param set /minecraft_robot/bridge camera_lossless true
ros2 topic echo /minecraft_robot/camera/source
```

PNG запрашивается до 2 раз в секунду, JPEG до 10. Установите false для возврата к JPEG. Частота зависит от компьютера, скорости сети и игровых тиков.

## IMU, время и координаты

imu • sensor_msgs/msg/Imu. orientation содержит кватернион x, y, z, w. angular_velocity измеряется в рад/с. linear_acceleration измеряется в м/с². На ровном полу в покое по Z ожидается около 9,81.

/clock • rosgraph_msgs/msg/Clock. Игровое время. Параметр use_sim_time:=true позволяет узлу использовать его. На паузе игровое время замирает. Для контроля потери связи используйте монотонные часы.

/tf и /tf_static связывают odom, base_link, колёса и датчики. В RViz установите Fixed Frame в odom.

## Трассы и результат

/rosrobot line создаёт трассу с чёрной полосой. /rosrobot maze создаёт три лабиринта. /rosrobot maze 2 начинает со второго. /rosrobot restart возвращает выбранного робота на старт. При перезапуске программы движения снова снимите исходные показания.

course/type • std_msgs/msg/String. Значения free, maze, line.
course/level • std_msgs/msg/Int32. Номер лабиринта от 1 до 3. Для линии и свободной езды приходит 0.
course/state • std_msgs/msg/Int64MultiArray. Номер уровня, номер попытки и флаг завершения.
course/complete • std_msgs/msg/Bool. true после финиша линии или последнего лабиринта. На финише мод останавливает робота до повтора.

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

## Создание своего пакета

В отдельной рабочей области создайте пакет Python и соберите его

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
