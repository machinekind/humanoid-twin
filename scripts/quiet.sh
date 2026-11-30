# shellcheck shell=bash
# quiet <command>...: runs a command and prints its output only if it fails.
quiet() {
    local out
    if ! out="$("$@" 2>&1)"; then
        printf '%s\n' "${out}" >&2
        return 1
    fi
}
