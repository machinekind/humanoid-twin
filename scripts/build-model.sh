#!/bin/bash
# Builds the Roboto Origin MJCF with the model builder of humanoid-lab at a
# pinned revision. The model and the lab checkout stay in .cache/.
set -euo pipefail

lab_revision=cc3f923be2cc41b5bdcc085ea94cd84079f70f91
preset=deploy_pd

lab="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/.cache/humanoid-lab"
if [ ! -d "${lab}/.git" ]; then
    git clone -q https://github.com/machinekind/humanoid-lab.git "${lab}"
fi
if [ "$(git -C "${lab}" rev-parse HEAD)" != "${lab_revision}" ]; then
    git -C "${lab}" fetch -q origin "${lab_revision}"
    git -C "${lab}" checkout -q --detach "${lab_revision}"
fi

PYTHONPATH="${lab}/src" python -m humanoid_lab.build_model \
    --robot roboto_origin --preset "${preset}"
