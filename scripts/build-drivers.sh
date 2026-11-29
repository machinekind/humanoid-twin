#!/bin/bash
# Builds motors_py and imu_py, the Python modules of the roboparty_deploy
# motor and IMU drivers, at the roboto_origin revision that Czesio pins. The
# tests drive the twin with them. The sources and the builds stay in .cache/.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/quiet.sh"

roboto_origin_revision=d94afba45ef029c5f77a268751ee638cc64c84d0
drivers=modules/roboparty_deploy/src

cache="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/.cache"
src="${cache}/roboto_origin"
if [ ! -d "${src}/.git" ]; then
    git clone -q --filter=blob:none --no-checkout --sparse \
        https://github.com/Roboparty/roboto_origin.git "${src}"
fi
git -C "${src}" sparse-checkout set "${drivers}/motors" "${drivers}/imu"
git -C "${src}" cat-file -e "${roboto_origin_revision}^{commit}" 2>/dev/null \
    || git -C "${src}" fetch -q origin "${roboto_origin_revision}"
git -C "${src}" checkout -q -f --detach "${roboto_origin_revision}"

for driver in motors imu; do
    quiet cmake -S "${src}/${drivers}/${driver}" -B "${cache}/drivers/${driver}" -G Ninja \
        -DPython3_EXECUTABLE="$(command -v python)"
    quiet cmake --build "${cache}/drivers/${driver}" --target "${driver}_py"
done
