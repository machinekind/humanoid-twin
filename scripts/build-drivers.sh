#!/bin/bash
# Builds motors_py and imu_py, the Python modules of the roboparty_deploy
# motor and IMU drivers, at the roboto_origin revision that Czesio pins. The
# tests drive the twin with them. The sources and the builds stay in .cache/.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/quiet.sh"
source "$(dirname "${BASH_SOURCE[0]}")/roboto-origin.sh"

drivers=modules/roboparty_deploy/src
checkout_roboto_origin "${drivers}/motors" "${drivers}/imu"

cache="$(dirname "${roboto_origin}")"
for driver in motors imu; do
    quiet cmake -S "${roboto_origin}/${drivers}/${driver}" -B "${cache}/drivers/${driver}" -G Ninja \
        -DPython3_EXECUTABLE="$(command -v python)"
    quiet cmake --build "${cache}/drivers/${driver}" --target "${driver}_py"
done
