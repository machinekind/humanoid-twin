#!/bin/bash
# Downloads robot.yaml of roboparty_deploy at the roboto_origin revision that
# Czesio pins, unless it is already there. It assigns the motors to buses,
# IDs, models and joints.
set -euo pipefail

roboto_origin_revision=d94afba45ef029c5f77a268751ee638cc64c84d0

out="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/.cache/robot.yaml"
stamp="${out}.revision"
if [ -f "${out}" ] && [ "$(cat "${stamp}" 2>/dev/null)" = "${roboto_origin_revision}" ]; then
    exit 0
fi
mkdir -p "$(dirname "${out}")"
curl -fsSL -o "${out}" \
    "https://raw.githubusercontent.com/Roboparty/roboto_origin/${roboto_origin_revision}/modules/roboparty_deploy/src/inference/robots/rpo/robot.yaml"
echo "${roboto_origin_revision}" > "${stamp}"
