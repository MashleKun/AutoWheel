#!/bin/bash
set -eo pipefail
source /opt/ros/humble/setup.bash
source /aw/install/local_setup.bash
export PYTHONPATH="/aw/vendor:${PYTHONPATH:-}"
case "$1" in
  test) exec timeout 100 python3 -u /aw/runtime/tests/selftest.py ;;
  ros|demo-ros) export PS1='[AutoWheel | Humble] \w $ '; exec bash --norc -i ;;
  demo|bench|mapping|navigation)
      profile=$1; shift
      if [[ $profile != demo && -f /work/config/bench.yaml ]]; then
          set -- "$@" calibration:=/work/config/bench.yaml
      fi
      if [[ $profile == navigation ]]; then
          set -- "$@" map:=/work/maps/current.yaml stations:=/work/maps/stations.yaml
      fi
      exec ros2 launch autowheel_bringup autowheel_all.launch.py "profile:=$profile" "$@" ;;
  pair) exec /aw/install/lib/autowheel_bringup/tof_reader --ros-args -p "topology:=$2" ;;
  save-map) exec /aw/install/lib/autowheel_slam/map_capture ;;
  lidar) exec /aw/install/lib/sllidar_ros2/sllidar_node --ros-args \
      -p serial_port:="$2" -p serial_baudrate:=460800 -p frame_id:=lidar_link \
      -p channel_type:=serial -p scan_mode:=Standard -p angle_compensate:=true -p inverted:=false ;;
  camera|person) exec python3 -u /aw/runtime/sensors/camera.py "$1" "$2" ;;
  tof) exec python3 -u /aw/runtime/sensors/tof.py "$2" "$3" ;;
  *) exit 2 ;;
esac
