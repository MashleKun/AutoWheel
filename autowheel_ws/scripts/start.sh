#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")/.."
source /opt/ros/humble/setup.bash
if [[ ! -f install/setup.bash ]]; then bash scripts/build.sh; fi
source install/setup.bash
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-83}" ROS_LOCALHOST_ONLY=1 OPENBLAS_NUM_THREADS=1
exec ros2 launch autowheel_bringup autowheel_all.launch.py "$@"
