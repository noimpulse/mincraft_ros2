# Loaded by the system Bash startup files on Ubuntu.
if [ -n "${BASH_VERSION:-}" ] && [ -r /opt/ros/jazzy/setup.bash ] &&
   { [ -z "${ROS_DISTRO:-}" ] || { [ "$ROS_DISTRO" = jazzy ] && ! command -v ros2 >/dev/null 2>&1; }; }; then
    case $- in
        *u*) set +u; . /opt/ros/jazzy/setup.bash; set -u ;;
        *) . /opt/ros/jazzy/setup.bash ;;
    esac
fi
