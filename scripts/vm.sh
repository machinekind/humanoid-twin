#!/bin/bash
# vm.sh <command>...: runs a command in the project directory in the Linux VM
# in which the twin runs on macOS. Creates and starts the VM first if needed.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/quiet.sh"

vm=humanoid-twin
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if ! command -v limactl >/dev/null; then
    echo "On macOS the twin runs in a Linux VM of Lima; install Lima with: brew install lima" >&2
    exit 1
fi

status="$(limactl list --format '{{.Status}}' "${vm}" 2>/dev/null || true)"
case "${status}" in
Running) ;;
"")
    echo "Creating the Linux VM ${vm}, which takes a few minutes the first time." >&2
    quiet limactl start --tty=false --name="${vm}" --mount-only="${root}:w" --set=".param.root = \"${root}\"" \
        "${root}/scripts/vm.yaml"
    ;;
*)
    echo "Starting the Linux VM ${vm}." >&2
    quiet limactl start --tty=false "${vm}"
    ;;
esac

exec limactl shell --workdir "${root}" "${vm}" "$@"
