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
if not source.is_dir():source=app.parent/'ros2_ws/src'
shutil.copytree(source/'minecraft_robot_bridge',ws/'src/minecraft_robot_bridge',dirs_exist_ok=True)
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
colcon build --symlink-install --packages-select minecraft_robot_bridge
cat > "$WS/robot_env.bash" <<'ENV'
# Source from any directory in a Bash terminal.
source /opt/ros/jazzy/setup.bash || return 1
source "$(dirname -- "${BASH_SOURCE[0]}")/install/local_setup.bash" || return 1
unset ROS_LOCALHOST_ONLY
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export FASTDDS_BUILTIN_TRANSPORTS=UDPv4
ENV
python3 - "$WS" <<'PY'
import pathlib,sys
(pathlib.Path(sys.argv[1])/'.studio-version').write_text('2.4.0\n')
PY
echo 'Workspace ready.'
