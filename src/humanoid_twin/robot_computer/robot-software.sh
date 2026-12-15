#!/usr/bin/env bash
# Runs joy_node, unless the second argument is "no-gamepad", and
# inference_node of roboparty_deploy with the policy of the first argument.
# The PID file holds the process group while inference_node runs. joy_node
# stops with it.

policy=$1
gamepad=$2
pid_file=$3

# shellcheck source=/dev/null
source "/opt/ros/${ROS_DISTRO}/setup.bash" || exit 1
source /opt/roboto_ws/install/setup.bash || exit 1
cd /opt/roboto_ws || exit 1
echo $$ > "$pid_file"
if [ "$gamepad" != no-gamepad ]; then
    ros2 run joy joy_node &
fi
ros2 launch roboparty_inference inference.launch.py robot:=rpo policy:="$policy"
jobs -p | xargs -r kill 2>/dev/null
wait
rm -f "$pid_file"
