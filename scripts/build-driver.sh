#!/bin/bash
# Builds motors_py, the Python module of the roboparty_deploy motor driver, at
# the roboto_origin revision that Czesio pins. The tests drive the twin with
# it. The sources and the build stay in .cache/.
set -euo pipefail

roboto_origin_revision=d94afba45ef029c5f77a268751ee638cc64c84d0
motors=modules/roboparty_deploy/src/motors

cache="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/.cache"
src="${cache}/roboto_origin"
if [ ! -d "${src}/.git" ]; then
    git clone -q --filter=blob:none --no-checkout --sparse \
        https://github.com/Roboparty/roboto_origin.git "${src}"
    git -C "${src}" sparse-checkout set "${motors}"
fi
git -C "${src}" cat-file -e "${roboto_origin_revision}^{commit}" 2>/dev/null \
    || git -C "${src}" fetch -q origin "${roboto_origin_revision}"
git -C "${src}" checkout -q -f --detach "${roboto_origin_revision}"

cmake -S "${src}/${motors}" -B "${cache}/driver" -G Ninja \
    -DPython3_EXECUTABLE="$(command -v python)" >/dev/null
cmake --build "${cache}/driver" --target motors_py
