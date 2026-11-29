#!/usr/bin/env bash
set -euo pipefail
APP=$(cd -- "$(dirname -- "$0")/.." && pwd)
WS=${1:?workspace path required}
if [[ ! -f /opt/ros/jazzy/setup.bash ]]; then echo 'Install ROS dependencies first.'; exit 2; fi
python3 - "$APP" "$WS" <<'PY'
import pathlib,shutil,sys
app,ws=map(pathlib.Path,sys.argv[1:])
ws.mkdir(parents=True,exist_ok=True)
source=app/'payload/ros2_ws/src'
shutil.copytree(source/'minecraft_robot_bridge',ws/'src/minecraft_robot_bridge',dirs_exist_ok=True)
# Students edit robot_lab. Never overwrite their copy on repair or upgrade.
for name in ('robot_lab','maze_school'):
    lab=ws/'src'/name
    if (source/name).is_dir() and not lab.exists():
        shutil.copytree(source/name,lab)
PY
# ROS setup scripts read optional unset variables; source them without nounset.
set +u
source /opt/ros/jazzy/setup.bash
set -u
cd -- "$WS"
if ! rosdep check --from-paths src/minecraft_robot_bridge --ignore-src --rosdistro jazzy; then
    rosdep update --rosdistro jazzy
    rosdep check --from-paths src/minecraft_robot_bridge --ignore-src --rosdistro jazzy
fi
colcon build --symlink-install --packages-select minecraft_robot_bridge robot_lab maze_school
python3 - "$WS" <<'PY'
import pathlib,sys
(pathlib.Path(sys.argv[1])/'.studio-version').write_text('2.2.0\n')
PY
echo 'Workspace ready.'
