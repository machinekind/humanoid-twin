"""The robot software: roboparty_deploy in the Roboto Origin Runtime container.

The container uses the host network, so it finds the motors on the CAN buses
of the twin, and gets the IMU pseudo-terminal of the twin as /dev/ttyUSB0 and
/dev/input for a gamepad. Its log is reduced to the events of inference_node,
joy_node and the drivers.
"""

import os
import re
from pathlib import Path

IMAGE = "humanoid-twin-robot:humble"
CONTAINER = "humanoid-twin-robot"

_NODE = re.compile(r"\[(INFO|WARN|ERROR|FATAL)\] \[[\d.]+\] \[(inference_node|main|joy_node)\]: (.*)")
_DRIVER = re.compile(r"\[(motors|imu)\] \[(warning|error|critical)\] (.*)")
_DIED = re.compile(r"\[ERROR\] \[[\w.-]+\]: process has died")
# The parameter dump and the button help that inference_node prints at start.
_SETUP = re.compile(r"^([A-Za-z_0-9 ]+: |Press '|Right Stick|LT/RT)")


def docker() -> list[str]:
    """The docker command, through sudo when the user cannot reach the daemon."""
    if os.environ.get("DOCKER_HOST") or os.access("/var/run/docker.sock", os.W_OK):
        return ["docker"]
    return ["sudo", "docker"]


def command(imu: Path, policy: str) -> list[str]:
    launch = f"ros2 launch roboparty_inference inference.launch.py robot:=rpo policy:={policy}"
    return [
        *docker(), "run", "--rm", "--init", "--name", CONTAINER,
        "--network", "host", "--ipc", "host",
        "--cap-add", "SYS_NICE", "--cap-add", "NET_ADMIN", "--cap-add", "IPC_LOCK",
        # roboparty_deploy raises its own real-time priority limit to 99.
        "--ulimit", "rtprio=99", "--ulimit", "memlock=-1",
        # A pseudo-terminal opens only through its own devpts, so it is mounted, not passed as a device.
        "-v", f"{imu}:/dev/ttyUSB0",
        "-v", "/dev/input:/dev/input", "--device-cgroup-rule", "c 13:* rmw",
        # Without udev in the container, SDL sees a pad plugged in later only this way.
        "-e", "SDL_JOYSTICK_DISABLE_UDEV=1",
        "-e", "RMW_IMPLEMENTATION=rmw_cyclonedds_cpp", "-e", "CAN_LOG=0",
        "-e", "RCUTILS_LOGGING_BUFFERED_STREAM=0", "-e", "PYTHONUNBUFFERED=1",
        IMAGE, "bash", "-c", f"ros2 run joy joy_node & exec {launch}",
    ]


def event(line: str) -> str | None:
    """The part of a log line worth showing, or None."""
    if match := _NODE.search(line):
        level, node, message = match.groups()
        if message.startswith("Press 'X'"):
            return "ready"
        if level == "INFO":
            return None if node == "inference_node" and _SETUP.match(message) else message
        return f"{level}: {message}"
    if match := _DRIVER.search(line):
        source, level, message = match.groups()
        return f"{level.upper()}: {source}: {message}"
    if _DIED.search(line):
        return "ERROR: inference_node exited"
    return None
