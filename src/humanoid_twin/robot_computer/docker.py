"""The Docker command line."""

import os
import subprocess


def command() -> list[str]:
    """The docker command, through sudo when the user cannot reach the daemon."""
    if os.environ.get("DOCKER_HOST") or os.access("/var/run/docker.sock", os.W_OK):
        return ["docker"]
    return ["sudo", "docker"]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([*command(), *args], capture_output=True, text=True, check=False)
