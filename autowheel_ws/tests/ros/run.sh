#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")/../.."
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_LOCALHOST_ONLY=1 OPENBLAS_NUM_THREADS=1
dir=$(mktemp -d)
echo "Reports: $dir"
export PYTHONPATH="$(python3 -m site --user-site):$PYTHONPATH" HOME=$dir
for mode in mapping navigation; do
    export ROS_DOMAIN_ID=103
    if [[ $mode == navigation ]]; then export ROS_DOMAIN_ID=104; fi
    timeout -s INT -k 6 24 bash scripts/start.sh profile:=$mode port:=18081 record:=false >"$dir/$mode.log" 2>&1 </dev/null &
    parent=$!
    sleep 3
    python3 tests/ros/room.py "$mode" &
    scan=$!
    if [[ $mode == mapping ]]; then
        sleep 9
        timeout 11 ros2 run autowheel_slam map_capture
    fi
    wait "$scan"
    if [[ $mode == navigation ]]; then
        grep -F 'Managed nodes are active' "$dir/$mode.log"
    fi
    wait "$parent" || test $? == 124
done
