# ROS 2 Jazzy. Справочник робота

## Первый запуск

Minecraft вычисляет движение и показания датчиков. Запущенный в Studio мост соединяется с игрой по TCP и публикует данные в ROS 2. Ваша программа подключается к топикам на этом же компьютере. Оставьте Studio открытой на время работы моста.

1. В Minecraft установите мод 2.4.0 и откройте мир с командами. Создайте робота командой /rosrobot spawn или трассу командой /rosrobot line.
2. При первой установке на вкладке «Подключение» нажмите «Установить ROS и мост». При обновлении готовой системы нажмите «Обновить мост». Дождитесь сообщения Workspace ready.
3. Укажите адрес игры, TCP-порт и пространство имён. Нажмите «Запустить мост». Чтобы изменить настройки, остановите мост и запустите его заново.
4. В терминале Ubuntu подключите окружение и проверьте список топиков. Запускайте собственную программу из этого терминала. Для остановки используйте Ctrl+C.

Вкладка «Телеметрия» читает последнюю локальную сводку моста. Если игровые тики остановились, через 1,2 секунды показания исчезают. RViz подписывается на ROS-топики напрямую.

## Доступ к ros2 из обычного терминала

На вкладке «Подключение» нажмите «Установить ROS 2 в систему» и введите пароль Ubuntu. Установщик подключит Jazzy для всех пользователей Bash в этой Ubuntu. Если Jazzy уже установлен, кнопка настроит терминал. После сообщения о готовности откройте новое окно Bash и выполните `ros2 --help`. В текущем окне можно сразу выполнить `source /opt/ros/jazzy/setup.bash`. Для собственных собранных пакетов дополнительно подключите их рабочую область.

## Окружение терминала

Открывайте новую оболочку Bash для каждого независимого процесса. Для стандартного пути Studio выполните

```bash
source ~/.local/share/minecraft-robot-studio/workspace/robot_env.bash
ros2 node list
ros2 topic list -t
```

Скрипт подключает Jazzy, установленный пакет моста и локальный обмен DDS. Если вы выбрали другую рабочую папку, возьмите путь из «Подключения». При отдельной установке из исходников подключите /opt/ros/jazzy/setup.bash и install/local_setup.bash своей рабочей области.

У всех процессов на машине должны совпадать ROS_DOMAIN_ID и настройки обнаружения. Для стандартной конфигурации Studio используются ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST и FASTDDS_BUILTIN_TRANSPORTS=UDPv4.

## Мост и адрес Minecraft

При запуске моста из Studio этот шаг пропустите. Для работы без Studio можно запустить мост вручную

```bash
ros2 launch minecraft_robot_bridge robot.launch.py host:=auto port:=8765 namespace:=minecraft_robot
```

host задаёт адрес компьютера с игрой. auto проверяет локальную машину и доступный шлюз WSL. Для игры на другом компьютере укажите его IPv4, например host:=192.168.1.50. Адрес 0.0.0.0 в конфигурации мода означает прослушивание интерфейсов. TCP-порт рассчитан на один мост и доверенную сеть.

port задаёт TCP-порт. По умолчанию 8765. namespace задаёт общий префикс топиков. camera_lossless:=true включает PNG. После изменения параметров подключения перезапустите мост.

## Пространство имён

Импортировать namespace в Python не нужно. ROS добавляет его к относительным именам топиков. Например, wheel_commands при namespace /lab/robot1 становится /lab/robot1/wheel_commands.

Во вкладке «Подключение» нажмите «Копировать окружение» и вставьте строку в Bash. Она подключит ROS и задаст переменную ROBOT_NS. Если у вас собственный пакет, также выполните source install/local_setup.bash в его собранной рабочей области.

```bash
ros2 topic list
ros2 topic info "$ROBOT_NS/wheel_commands"
ros2 run my_package my_node --ros-args -r __ns:="$ROBOT_NS"
```

Замените my_package и my_node своими именами. Переменная ROBOT_NS служит сокращением в Bash. Передавайте её явно через __ns. При смене пространства имён заново скопируйте окружение и перезапустите свою ноду.

Предположим, мост запущен с namespace:=lab/robot1. Нода с относительной подпиской на scan и пространством /lab/robot1 читает /lab/robot1/scan. Имя /minecraft_robot/scan с начальным слешем всегда обращается к этому полному пути.

Укажите пространство при запуске Python-файла

```bash
python3 my_node.py --ros-args -r __ns:=/lab/robot1
```

Для установленного пакета

```bash
ros2 run maze_school follow_line --ros-args -r __ns:=/lab/robot1
```

Для запуска из папки отдельного примера в Studio нажмите «Копировать запуск примера». Если терминал открыт в общем каталоге robot_examples, укажите путь к примеру

```bash
ros2 launch ./maze/start.launch.py namespace:=/lab/robot1
```

В Python можно указать super().__init__('driver', namespace='/lab/robot1'). Удобнее хранить в коде относительные имена и задавать префикс при запуске. Для переназначения одного топика используйте -r scan:=/lab/robot1/scan.

В Studio сохраните то же имя для панели и RViz. Выбор конкретной машины в мире выполняет /rosrobot select. Один мост обслуживает одного выбранного робота. Пространство имён само по себе не переключает сущность Minecraft.

## Четыре мотора

Топик wheel_commands принимает std_msgs/msg/Float64MultiArray. Поле data содержит ровно четыре конечных числа в рад/с. Порядок всегда один

0   front_left     переднее левое
1   front_right    переднее правое
2   rear_left      заднее левое
3   rear_right     заднее правое

Положительная скорость вращает колесо вперёд. Отрицательная включает задний ход. Предел каждого привода составляет ±20 рад/с. Скорость 5 рад/с при радиусе 0,20 м соответствует 1 м/с без скольжения.

Передавайте цели каждые 0,05 с. Через 0,5 с без обновления мост обнуляет цель. Инерция определяет фактический тормозной путь. Запускайте один источник команд движения за раз.

Проверка из терминала на свободном участке. Команда действует до Ctrl+C

```bash
ros2 topic pub -r 20 /minecraft_robot/wheel_commands std_msgs/msg/Float64MultiArray "{data: [2.0, 3.0, 2.0, 3.0]}"
```

Левый борт вращается медленнее правого, поэтому робот поворачивает влево.

## Один мотор и остановка

Каждый из четырёх топиков принимает std_msgs/msg/Float64 с полем data в рад/с. Таймер обновления отдельный для каждого мотора.

wheels/front_left/command
wheels/front_right/command
wheels/rear_left/command
wheels/rear_right/command

```bash
ros2 topic pub -r 20 /minecraft_robot/wheels/front_left/command std_msgs/msg/Float64 "{data: 2.0}"
```

Остановите периодическую отправку и задайте нули всем четырём моторам

```bash
ros2 topic pub --once /minecraft_robot/wheel_commands std_msgs/msg/Float64MultiArray "{data: [0.0, 0.0, 0.0, 0.0]}"
```

Если другой узел продолжает публиковать, следующая команда снова изменит цели.

## Линейная и угловая скорость

cmd_vel принимает geometry_msgs/msg/Twist. linear.x задаёт движение вперёд в м/с, angular.z задаёт поворот в рад/с. Положительный поворот направлен влево. Остальные компоненты мост игнорирует.

Для колеи 0,84 м и радиуса 0,20 м мост рассчитывает левую скорость как (v − 0,42ω) / 0,20, правую как (v + 0,42ω) / 0,20. Если превышен предел, обе скорости пропорционально уменьшаются. Скольжение меняет реальный радиус поворота.

```bash
ros2 topic pub -r 20 /minecraft_robot/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.3}, angular: {z: 0.2}}"
```

## Собственная нода на Python

Сохраните код как read_ticks.py. Узел выводит данные при поступлении каждого сообщения.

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

create_subscription принимает тип, топик, функцию обработки и QoS. Число 1 задаёт глубину очереди. spin вызывает обработчики сообщений и таймеров. Долгое ожидание внутри обработчика задерживает остальные события однопоточного узла.

## Отправка команд из Python

Следующие строки вставляются внутрь собственного класса Node. Создайте издатель один раз в __init__. Для периодического управления используйте таймер.

```python
from std_msgs.msg import Float64MultiArray

# Внутри __init__
self.motor = self.create_publisher(Float64MultiArray, 'wheel_commands', 1)
self.timer = self.create_timer(0.05, self.control)

# Метод класса
def control(self):
    targets = [2.0, 2.0, 2.0, 2.0]
    self.motor.publish(Float64MultiArray(data=targets))
```

create_publisher принимает тип, имя и QoS. publish принимает экземпляр сообщения. create_timer принимает период в секундах и функцию без аргументов. В рабочей программе проверяйте свежесть измерений и бампер перед каждой командой. Полный пример с остановкой лежит в отдельном архиве в encoders/robot_lab/encoder_trial.py.

## Энкодеры и одометрия

encoder_ticks • std_msgs/msg/Int64MultiArray. Четыре накопленных счётчика в порядке моторов. При движении назад показания уменьшаются. За оборот приходит 1024 отсчёта.

Сохраните начальное значение N0. Путь качения одного колеса в метрах равен (N − N0) × 2π × 0,20 / 1024. При буксовании корпус проезжает меньше. После переноса на новый уровень снова снимите начальные значения.

joint_states • sensor_msgs/msg/JointState. name содержит имена шарниров, position углы в радианах, velocity скорости в рад/с.

odom • nav_msgs/msg/Odometry. pose.pose содержит оценку положения и ориентации, twist.twist — скорость. Мост оценивает путь и курс по колёсам, наклон по IMU. Ошибка накапливается. При смене робота или попытки начало отсчёта обновляется.

## Датчик линии и бампер

Единственная направленная вниз линза находится спереди на средней линии шасси, перед бампером. В системе base_link центр линзы расположен на 0,70 м впереди центра робота и на 0,13 м над опорной плоскостью на ровном полу. Луч поворачивается вместе с корпусом. Оранжевый корпус и нижнюю линзу видно в Minecraft и на модели RViz.

line_sensor • std_msgs/msg/Int32. data от 0 до 4095. Светлое покрытие даёт малое число, тёмное — большое. Значение −1 означает отсутствие поверхности. Проверяйте его до сравнения с порогом. Для своего покрытия измерьте оба цвета и выберите порог между ними.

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

В Studio выберите «Облако 3D» и перетащите изображение мышью для поворота. Локальный просмотр показывает до 2048 точек одного кадра. Чтобы увидеть все возвраты, откройте RViz и дисплей 3D lidar. Для вида сверху в Studio выберите «Срез сверху».


points • sensor_msgs/msg/PointCloud2 в laser_link. Один кадр содержит до 8192 измеренных точек. Лучи равномерно распределены по телесному углу в пределах 360° по азимуту и от −45° до +35° по высоте. Дальность 16 м. Поля x, y, z имеют тип FLOAT32 и измеряются в метрах. X направлен вперёд, Y влево, Z вверх. Лучи учитывают блоки и хитбоксы живых сущностей. Пустые возвраты пропускаются.

scan • sensor_msgs/msg/LaserScan. Центральный слой из 360 дальностей. ranges[180] смотрит вперёд, [270] влево, [90] вправо. Для пустого луча приходит inf. Угол луча i равен angle_min + i × angle_increment.

```python
from sensor_msgs.msg import PointCloud2
from rclpy.qos import qos_profile_sensor_data

self.create_subscription(PointCloud2, 'points', self.cloud, qos_profile_sensor_data)
```

Пример разбора массива с учётом смещений полей и размера строки находится в camera_lidar/maze_school/perception.py.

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

## QoS и диагностика

Для points, scan, imu, front_range, изображений, CameraInfo и telemetry используйте qos_profile_sensor_data. В RViz выберите Best Effort. Для команд, энкодеров, бампера и состояния трассы подходит Reliable с очередью 1.

status • std_msgs/msg/String с состоянием TCP. telemetry • std_msgs/msg/String со сводкой JSON без пикселей и облака. command и command_result используются Python-клиентом для подтверждаемых команд.

```bash
ros2 node info /minecraft_robot/bridge
ros2 topic info /minecraft_robot/points -v
ros2 topic hz /minecraft_robot/points
ros2 topic echo /minecraft_robot/imu --qos-reliability best_effort
ros2 topic echo /minecraft_robot/status
```

Если узлы отсутствуют, проверьте окружение терминала и Studio и ROS_DOMAIN_ID. Если мост виден, но измерения стоят, проверьте мир, паузу, выбранного робота и IP. Если команды видны, но движение прерывается, проверьте частоту отправки и наличие конкурирующих издателей.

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

Редактируйте src/my_driver/my_driver/driver.py в любом редакторе. После добавления модулей или точек входа повторите сборку и подключите окружение заново. Для C++ используйте ament_cmake и rclcpp.
