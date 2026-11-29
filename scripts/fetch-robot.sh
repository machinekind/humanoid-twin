#!/bin/bash
# Checks out the robot model, rpo_description, and robot.yaml of
# roboparty_deploy from roboto_origin.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/roboto-origin.sh"

checkout_roboto_origin modules/rpo_description modules/roboparty_deploy/src/inference/robots/rpo
