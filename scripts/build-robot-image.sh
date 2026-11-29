#!/bin/bash
# Builds the image of the robot software, unless it exists: the Dockerfile of
# Roboto Origin Runtime at the revision that Czesio pins, with roboparty_deploy
# from its main branch.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/quiet.sh"

runtime_revision=0900fafe73df4e77cf58cca8e9c419d990acdbbc
image=humanoid-twin-robot:humble

docker=(docker)
[ -n "${DOCKER_HOST:-}" ] || [ -w /var/run/docker.sock ] || docker=(sudo docker)
if "${docker[@]}" image inspect "${image}" >/dev/null 2>&1; then
    exit 0
fi

runtime="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/.cache/runtime"
if [ ! -d "${runtime}/.git" ]; then
    git clone -q https://github.com/AntonVynohradov/Roboto-Origin-Runtime.git "${runtime}"
fi
git -C "${runtime}" cat-file -e "${runtime_revision}^{commit}" 2>/dev/null \
    || git -C "${runtime}" fetch -q origin "${runtime_revision}"
git -C "${runtime}" checkout -q --detach "${runtime_revision}"

echo "Building ${image}, which takes a while the first time."
quiet "${docker[@]}" build -t "${image}" --build-arg DEPLOY_REF=main \
    -f "${runtime}/docker/Dockerfile" "${runtime}"
