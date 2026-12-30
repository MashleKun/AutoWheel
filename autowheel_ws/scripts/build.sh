#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")/.."
source /opt/ros/humble/setup.bash
m=src/autowheel_bringup/config/aw-person-320.onnx
if [[ ! -f "$m" && -f ../hardware/offline/models/aw-person-320.onnx ]]; then cp ../hardware/offline/models/aw-person-320.onnx "$m"; fi
export MAKEFLAGS=-j2 CMAKE_BUILD_PARALLEL_LEVEL=2
colcon build --merge-install --parallel-workers 3 --cmake-args -DCMAKE_BUILD_TYPE=Release "$@"
