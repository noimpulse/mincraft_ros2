# Source this file in each Bash terminal.
source /opt/ros/jazzy/setup.bash || return 1
source "$(dirname -- "${BASH_SOURCE[0]}")/install/local_setup.bash" || return 1
unset ROS_LOCALHOST_ONLY
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export FASTDDS_BUILTIN_TRANSPORTS=UDPv4
