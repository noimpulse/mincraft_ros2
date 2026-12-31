# Сборка и разработка

Команды ниже рассчитаны на Ubuntu или WSL и запускаются из корня репозитория.

## Версии и контакты

Номер выпуска задаёт файл `VERSION`. Мод, Studio и пакеты `minecraft_robot_bridge`, `robot_lab`, `maze_school` выходят вместе. Даже если код упражнения не менялся, версия его пакета указывает, с каким выпуском его проверяли.

Перед выпуском обновите `VERSION`, версии в `package.xml` и `setup.py` трёх пакетов, а также `mod/src/main/resources/fabric.mod.json`. Обновите JAR в `mod/prebuilt/`. Сборщик сверяет версии, контакты пакетов и метаданные мода до упаковки.

В `package.xml` обязательное поле лицензии содержит `NOASSERTION`. Лицензия проекта не указана. Для связи используйте [GitHub Issues](https://github.com/noimpulse/mincraft_ros2/issues). Адрес GitHub в метаданных служит идентификатором сопровождающего.

## Упаковка установщика

Для упаковки готового мода из `mod/prebuilt/` достаточно Python 3.10 или новее.

```bash
python3 tools/build_release.py --release-dir dist/MinecraftRobotStudio-2.4.0-final
python3 tools/verify_release.py dist/MinecraftRobotStudio-2.4.0-final
```

После изменений в Java соберите новый мод. Понадобятся JDK 27 и доступ к зависимостям Gradle и Fabric.

```bash
python3 tools/build_release.py --build-mod --output dist/MinecraftRobotStudio-2.4.0.run
```

Если у вас уже есть remapped JAR, передайте его через `--mod-jar /path/to/rosrobot.jar`. Идентификатор мода должен быть `rosrobot`, а его версия должна совпадать с файлом `VERSION`. Параметр `--source-zip dist/MinecraftRobotStudio-2.4.0-source.zip` создаёт отдельный архив исходников. В ZIP входит тот же JAR, что и в установщик. В финальном комплекте исходники и автономный ROS-мост размещаются в extras/.

Рядом с установщиком появится `SHA256SUMS.txt`. Упаковщик записывает одинаковые даты и владельцев файлов в tar, поэтому повторная сборка с теми же входными файлами даёт тот же результат. Установщик использует готовый JAR и включает исходники ROS-пакета, которые нужны для сборки рабочего пространства на компьютере пользователя.

## Что править

- `mod/src/main/java/dev/rosrobot/DriveDynamics.java` — моторы, шины и движение корпуса. Класс можно проверять отдельно от Minecraft.
- `Terrain.java` в том же каталоге — выбор коэффициентов для поверхности, `RobotEntity.java` — контакт с миром, коллизии и показания датчиков.
- `BridgeServer.java` — TCP-связь со стороны Minecraft. Сетевой поток обменивается готовыми снимками состояния. Чтение мира остаётся в игровом потоке.
- `ros2_ws/src/minecraft_robot_bridge/minecraft_robot_bridge/` — транспорт, ROS-мост, одометрия и класс `Robot`. При смене выбранного робота мост сбрасывает моторные команды.
- `studio/robot_studio/` — окно Studio, телеметрия, установка и запуск моста. Программу для движения пишут отдельно, в `ros2_ws/src/maze_school/` можно посмотреть образцы.

## Проверки

Для тестов Python установите Pillow (python3-pil). Minecraft и ROS для них не нужны. Контроллер на упрощённой геометрии трасс с Java-моделью привода проверяет python3 tools/check_course.py.

```bash
python3 -m unittest discover -s studio/tests -v
PYTHONPATH=ros2_ws/src/minecraft_robot_bridge python3 -m unittest discover -s ros2_ws/src/minecraft_robot_bridge/test -v
PYTHONPATH=ros2_ws/src/maze_school python3 -m unittest discover -s ros2_ws/src/maze_school/test -v
```

Чтобы проверить физику отдельно от Gradle, скомпилируйте четыре Java-файла.

```bash
mkdir -p /tmp/robot-physics
javac -d /tmp/robot-physics \
  mod/src/main/java/dev/rosrobot/{Drive,Surface,DriveDynamics}.java \
  mod/src/test/java/dev/rosrobot/PhysicsChecks.java
java -cp /tmp/robot-physics dev.rosrobot.PhysicsChecks
```

После обновления JAR полностью перезапустите Minecraft и повторите проверку связи и движения в игре. Сетевые тесты Python используют подставную ROS-шину. Для проверки DDS нужны запущенные ROS 2 и Studio на целевой машине. Подробнее в [записях о проверках](verification.md).
