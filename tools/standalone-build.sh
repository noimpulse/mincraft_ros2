#!/usr/bin/env bash
set -eo pipefail
cd -- "$(dirname -- "$0")"
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --base-paths src
echo 'Сборка завершена. Выполните source env.bash'
