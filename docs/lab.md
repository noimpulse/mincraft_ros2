# Minecraft Robot Studio 2.3.0

## Что установить

На компьютере с игрой замените предыдущий rosrobot на rosrobot-2.3.0.jar. Нужны Minecraft Java 1.20.1, Fabric Loader 0.20.0, Fabric API и Java 27. После замены полностью перезапустите игру.

На Ubuntu 24.04 или WSL2 установите Studio командой bash MinecraftRobotStudio-2.3.0.run. На вкладке «Подключение» нажмите «Установить ROS и мост» при первой установке или «Обновить мост» при переходе с 2.2. Дождитесь Workspace ready. Старые учебные файлы в вашей рабочей области сохраняются.

Studio показывает датчики, открывает RViz, редактирует файлы и содержит справочник API ROS 2. Мост и программы запускаются в отдельных терминалах Ubuntu. После настройки можно закрыть Studio.

## Терминал 1. Мост

Укажите IP компьютера с Minecraft, порт 8765 и namespace minecraft_robot. Нажмите «Копировать команду моста» и вставьте её в терминал. В стандартной конфигурации команда выглядит так

```bash
source ~/.local/share/minecraft-robot-studio/workspace/robot_env.bash
ros2 launch minecraft_robot_bridge robot.launch.py host:=auto namespace:=minecraft_robot
```

Замените auto на локальный IP игры, если она на другом компьютере. Мод принимает один TCP-мост. Порт открывайте только в доверенной сети.

Если работаете без Studio, распакуйте MinecraftRobotBridge-2.3.0.zip в домашнюю папку. При установленном ROS 2 Jazzy Desktop и ros-dev-tools выполните

```bash
cd ~/robot_bridge
sudo apt install python3-pil
bash build.sh
source env.bash
ros2 launch minecraft_robot_bridge robot.launch.py host:=auto namespace:=minecraft_robot
```

Выберите один вариант запуска. Оставьте терминал моста открытым.

## Терминал 2. Учебные программы

Распакуйте MinecraftRobotExamples-2.3.0.zip в домашнюю папку Ubuntu. В архиве уже есть каталог robot_examples. Храните его на файловой системе Linux. Для первой сборки нужны ROS 2 Jazzy Desktop, ros-dev-tools и python3-numpy.

```bash
cd ~/robot_examples
bash build.sh
source env.bash
ros2 node list
```

В каждом следующем терминале достаточно выполнить source ~/robot_examples/env.bash. Собственные ноды можно запускать из любого каталога. Для одновременной работы запускайте по одному процессу в каждом терминале. Останавливайте их через Ctrl+C. Одновременно используйте один узел управления колёсами.

## Трасса с линией

В открытом мире с разрешёнными командами введите /rosrobot line. Нужно свободное пространство 53 × 19 блоков высотой 5 над игроком. Робот появится у левого края чёрной полосы. Отойдите в сторону и оставьте игру без паузы.

```bash
ros2 run maze_school follow_line --ros-args -r __ns:=/minecraft_robot
```

В src/maze_school/maze_school/line.py находятся подписки, проверка связи и отправка команд. Файл edge.py вычисляет скорости моторов. Единственный нижний датчик сообщает темноту. На чёрном узел поворачивает влево, на белом вправо. Гироскоп и начальное направление помогают удерживать курс. Координаты полосы программе неизвестны. Для запуска поставьте робота в стартовое положение командой /rosrobot restart.

Трасса проверяет десять промежуточных ворот. На золотой площадке мод подтверждает финиш, останавливает робота и выводит сообщение. Для следующей попытки выполните /rosrobot restart и запустите программу заново. Если пропустить ворота, повторите заезд со старта.

Порог и скорость можно изменить при запуске

```bash
ros2 run maze_school follow_line --ros-args -r __ns:=/minecraft_robot -p threshold:=2200 -p speed:=3.0
```

Регулятор рассчитан на эту трассу с плавной сменой общего направления. Для крутых углов и перекрёстков потребуется другая стратегия поиска края.

## Три лабиринта

В игре выполните /rosrobot maze. Арены занимают 39 × 99 блоков высотой 6. Команды /rosrobot maze 2 и /rosrobot maze 3 строят комплект со стартом на выбранном уровне. После финиша игра переносит робота на следующую трассу. На третьем финише робот останавливается.

```bash
ros2 launch maze_school course.launch.py namespace:=minecraft_robot
```

Для отдельного уровня добавьте level:=2 и начните на старте второго лабиринта. В level_1.py, level_2.py и level_3.py заданы известные маршруты. navigator.py принимает данные ROS, steering.py корректирует движение по энкодерам, IMU и горизонтальному срезу лидара. После столкновения верните робота на старт и запустите узел повторно.

## Камера и 3D-лидар

Наблюдатель можно запустить параллельно с любым заездом.

```bash
source ~/robot_examples/env.bash
ros2 run maze_school sensors --ros-args -r __ns:=/minecraft_robot
```

sensors.py подписывается на RGB и PointCloud2. perception.py выделяет жёлтые пиксели и ищет ближайшую точку впереди в полосе шириной с шасси. В RViz включите Gold mask. Топик lesson/clearance показывает расстояние от лидара. На склоне в зону измерения может попасть пол.

## Другие примеры

```bash
ros2 run robot_lab observe --ros-args -r __ns:=/minecraft_robot
ros2 run robot_lab encoder_trial --ros-args -r __ns:=/minecraft_robot -p ticks:=512 -p speed:=2.0
```

Первая команда показывает поток данных. Вторая запускает колёса на свободном участке до порога энкодеров. Запускайте команды по отдельности.

Если мост использует namespace:=lab/one, во всех командах замените /minecraft_robot на /lab/one. В launch-файле используйте namespace:=lab/one. В Studio сохраните то же имя для панели и RViz.

При добавлении файлов или точек входа повторите bash build.sh и source env.bash. Для редактирования откройте ~/robot_examples/src в любом редакторе.

## Проверка связи

```bash
ros2 node list
ros2 topic echo /minecraft_robot/course/type
ros2 topic echo /minecraft_robot/line_sensor
ros2 topic hz /minecraft_robot/points
```

Для перехода к следующей команде нажмите Ctrl+C. При пустом списке проверьте окружение и ROS_DOMAIN_ID. При остановке данных проверьте игровой мир, паузу, выбранного робота и терминал моста. В одиночной игре при переключении окон можно отключить паузу по потере фокуса сочетанием F3+P.
