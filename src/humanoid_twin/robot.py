"""The robot computer and the robot software on it.

The robot computer is the Roboto Origin Runtime container. It runs until it
is switched off, whatever the robot software does. It uses the host network,
so it finds the motors on the CAN buses of the twin, and gets the IMU
pseudo-terminal of the twin as /dev/ttyUSB0 and /dev/input for a gamepad.

The robot software is joy_node and inference_node of roboparty_deploy, which
run in the container until inference_node ends, for example after a safety
stop. Its log is reduced to the events of the nodes and the drivers.
"""

import os
import re
import subprocess
from pathlib import Path

IMAGE = "humanoid-twin-robot:humble"
CONTAINER = "humanoid-twin-robot"
IMU = "/dev/ttyUSB0"
SESSION = "/tmp/robot-software.pid"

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


def _docker(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([*docker(), *args], capture_output=True, text=True)


def _computer_imu() -> str | None:
    """The IMU terminal of the running robot computer, or None if it is off."""
    result = _docker(
        "inspect", "--format",
        f'{{{{if .State.Running}}}}{{{{range .Mounts}}}}{{{{if eq .Destination "{IMU}"}}}}{{{{.Source}}}}{{{{end}}}}{{{{end}}}}{{{{end}}}}',
        CONTAINER,
    )
    return result.stdout.strip() or None if result.returncode == 0 else None


def switch_on(imu: Path) -> None:
    """Start the robot computer, unless it already runs with this IMU terminal."""
    if _computer_imu() == str(imu):
        return
    _docker("rm", "-f", CONTAINER)
    result = _docker(
        "run", "-d", "--rm", "--init", "--name", CONTAINER,
        "--network", "host", "--ipc", "host",
        "--cap-add", "SYS_NICE", "--cap-add", "NET_ADMIN", "--cap-add", "IPC_LOCK",
        # roboparty_deploy raises its own real-time priority limit to 99.
        "--ulimit", "rtprio=99", "--ulimit", "memlock=-1",
        # A pseudo-terminal opens only through its own devpts, so it is mounted, not passed as a device.
        "-v", f"{imu}:{IMU}",
        "-v", "/dev/input:/dev/input", "--device-cgroup-rule", "c 13:* rmw",
        # Without udev in the container, SDL sees a pad plugged in later only this way.
        "-e", "SDL_JOYSTICK_DISABLE_UDEV=1",
        "-e", "RMW_IMPLEMENTATION=rmw_cyclonedds_cpp", "-e", "CAN_LOG=0",
        "-e", "RCUTILS_LOGGING_BUFFERED_STREAM=0", "-e", "PYTHONUNBUFFERED=1",
        IMAGE, "sleep", "infinity",
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())


def switch_off() -> bool:
    """Stop the robot computer. Says whether it was running."""
    return _docker("stop", "-t", "3", CONTAINER).returncode == 0


def software_running() -> bool:
    return _docker("exec", CONTAINER, "bash", "-c", f"kill -0 $(cat {SESSION}) 2>/dev/null").returncode == 0


def software(policy: str) -> list[str]:
    """The command that runs the robot software in the robot computer until
    inference_node ends. The software runs in a session of its own, which
    stop_software ends."""
    script = (
        "source /opt/ros/humble/setup.bash && source /opt/roboto_ws/install/setup.bash"
        f" && cd /opt/roboto_ws && echo $$ > {SESSION}"
        " && { ros2 run joy joy_node & joy=$!;"
        f" ros2 launch roboparty_inference inference.launch.py robot:=rpo policy:={policy};"
        f" kill $joy; wait; rm -f {SESSION}; }}"
    )
    return [*docker(), "exec", CONTAINER, "setsid", "--wait", "bash", "-c", script]


def stop_software() -> None:
    _docker("exec", CONTAINER, "bash", "-c", f"kill -INT -- -$(cat {SESSION}) 2>/dev/null")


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
