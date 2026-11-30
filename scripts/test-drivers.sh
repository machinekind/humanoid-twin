#!/bin/bash
# Runs the tests against the roboparty_deploy drivers in a network namespace
# of their own, where they may create a vcan interface. Where the kernel
# refuses that namespace to a user, sudo creates it and the tests run as the
# user with only the capability to add the interface.
set -euo pipefail

export PYTHONPATH=.cache/drivers/motors:.cache/drivers/imu
tests=(pytest tests/test_drivers.py)

if unshare -rn ip link add probe type vcan 2>/dev/null; then
    exec unshare -rn "${tests[@]}"
fi
echo "Asking sudo for a network namespace, which the kernel refuses to users."
exec sudo unshare -n setpriv --reuid="$(id -u)" --regid="$(id -g)" --init-groups \
    --inh-caps=+net_admin --ambient-caps=+net_admin \
    env HOME="${HOME}" PATH="${PATH}" PYTHONPATH="${PYTHONPATH}" "${tests[@]}"
