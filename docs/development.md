# Сборка и разработка

Команды ниже рассчитаны на Ubuntu или WSL и запускаются из корня репозитория.

## Версии и контакты

Перед выпуском обновите `VERSION`, версии в `package.xml` и `setup.py` трёх пакетов, а также `mod/src/main/resources/fabric.mod.json`. Обновите JAR в `mod/prebuilt/`. Сборщик сверяет версии, контакты пакетов и метаданные мода до упаковки.

Лицензия проекта не указана. В `package.xml` используется `NOASSERTION`. Для связи с командой — [GitHub Issues](https://github.com/noimpulse/mincraft_ros2/issues).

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

Собранный JAR можно передать через `--mod-jar`. Параметр `--source-zip` задаёт путь для архива исходников.

При сборке через `--release-dir` используйте новую папку. Исходники и отдельный мост появятся в `extras/`, контрольные суммы — в `SHA256SUMS.txt`.

## Исходники

- `mod/src/main/java/dev/rosrobot/DriveDynamics.java` — моторы, шины и движение корпуса.
- `Terrain.java` в том же каталоге — выбор коэффициентов для поверхности, `RobotEntity.java` — контакт с миром, коллизии и показания датчиков.
- `BridgeServer.java` — TCP-связь со стороны Minecraft. Сетевой поток обменивается готовыми снимками состояния. Чтение мира остаётся в игровом потоке.
- `ros2_ws/src/minecraft_robot_bridge/minecraft_robot_bridge/` — транспорт, ROS-мост, одометрия и класс `Robot`.
- `studio/robot_studio/` — окно Studio, телеметрия, установка и запуск моста. Программу для движения пишут отдельно, в `ros2_ws/src/maze_school/` можно посмотреть образцы.

## Проверки

Для тестов Python установите `python3-pil` и `python3-numpy`. Сценарий `python3 tools/check_course.py` отдельно проверяет маршруты с Java-моделью привода.

```bash
python3 -m unittest discover -s studio/tests -v
PYTHONPATH=ros2_ws/src/minecraft_robot_bridge python3 -m unittest discover -s ros2_ws/src/minecraft_robot_bridge/test -v
PYTHONPATH=ros2_ws/src/maze_school python3 -m unittest discover -s ros2_ws/src/maze_school/test -v
```

### Физика без Gradle

```bash
mkdir -p /tmp/robot-physics
javac -d /tmp/robot-physics \
  mod/src/main/java/dev/rosrobot/{Drive,Surface,DriveDynamics}.java \
  mod/src/test/java/dev/rosrobot/PhysicsChecks.java
java -cp /tmp/robot-physics dev.rosrobot.PhysicsChecks
```

После замены JAR перезапустите Minecraft. Ручные проверки описаны в [протоколе испытаний](verification.md).
