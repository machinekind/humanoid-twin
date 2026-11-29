#!/bin/bash
# Creates or removes the virtual CAN buses between the twin and the robot
# software. Each bus is a vxcan pair: the robot software sees can0 to can3,
# and the twin listens on twin_can0 to twin_can3. Needs root.
#
# Usage: sudo scripts/can.sh up|down
set -euo pipefail

buses=(can0 can1 can2 can3)

case "${1:-}" in
    up)
        for bus in "${buses[@]}"; do
            ip link add "twin_${bus}" type vxcan peer name "${bus}"
            ip link set "twin_${bus}" up
            ip link set "${bus}" up
        done
        ;;
    down)
        for bus in "${buses[@]}"; do
            ip link del "twin_${bus}" 2>/dev/null || true
        done
        ;;
    *)
        echo "Usage: $0 up|down" >&2
        exit 1
        ;;
esac
