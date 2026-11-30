"""The robot computer: the Roboto Origin Runtime container in place of the
computer of the robot.

It runs until it is switched off, whatever the robot software does. On the
host network, it finds the motors on the CAN buses of the twin. It gets the
IMU pseudo-terminal of the twin as /dev/ttyUSB0 and, for a gamepad,
/dev/input. While it runs, it touches a heartbeat file every second, which
tells the twin that it is on.
"""

import time
from typing import TYPE_CHECKING

from humanoid_twin.paths import CACHE
from humanoid_twin.robot_computer import docker

if TYPE_CHECKING:
    from pathlib import Path

IMAGE = "humanoid-twin-robot:humble"
IMU = "/dev/ttyUSB0"
SHARED = "/run/humanoid-twin"  # where the heartbeat directory is in the container
STALE = 3.0  # seconds after which a heartbeat that stopped means the computer is off
CAPABILITIES = ("SYS_NICE", "NET_ADMIN", "IPC_LOCK")
# roboparty_deploy raises its own real-time priority limit to 99.
LIMITS = ("rtprio=99", "memlock=-1")
ENVIRONMENT = {
    "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp",
    "CAN_LOG": "0",
    "RCUTILS_LOGGING_BUFFERED_STREAM": "0",
    "PYTHONUNBUFFERED": "1",
}
# Without udev in the container, SDL sees a pad plugged in later only this way.
GAMEPAD = ("-v", "/dev/input:/dev/input", "--device-cgroup-rule", "c 13:* rmw", "-e", "SDL_JOYSTICK_DISABLE_UDEV=1")


class RobotComputer:
    def __init__(
        self,
        name: str = "humanoid-twin-robot",
        network: str = "host",
        gamepad: bool = True,
        heartbeat: Path = CACHE / "robot-computer/alive",
    ):
        self.name = name
        self._network = network
        self._gamepad = gamepad
        self._heartbeat = heartbeat

    def is_on(self) -> bool:
        """Whether the heartbeat is fresh. Needs neither Docker nor root."""
        try:
            return time.time() - self._heartbeat.stat().st_mtime < STALE
        except FileNotFoundError:
            return False

    def container_running(self) -> bool:
        """Whether the container runs, as Docker sees it."""
        return bool(self._mounts())

    def switch_on(self, imu: Path) -> None:
        """Start the container, unless it already runs with this IMU terminal."""
        # A pseudo-terminal opens only through its own devpts, so it is mounted, not passed as a device.
        mounts = {IMU: str(imu), SHARED: str(self._heartbeat.parent)}
        if mounts.items() <= self._mounts().items():
            return
        docker.run("rm", "-f", self.name)
        self._heartbeat.parent.mkdir(parents=True, exist_ok=True)
        beat = f"while :; do touch {SHARED}/{self._heartbeat.name}; sleep 1; done"
        result = docker.run(
            "run", "-d", "--rm", "--init", "--name", self.name, "--network", self._network,
            *_each("--cap-add", CAPABILITIES),
            *_each("--ulimit", LIMITS),
            *_each("-v", [f"{source}:{destination}" for destination, source in mounts.items()]),
            *_each("-e", [f"{name}={value}" for name, value in ENVIRONMENT.items()]),
            *(GAMEPAD if self._gamepad else ()),
            IMAGE, "bash", "-c", beat,
        )  # fmt: skip
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip())

    def switch_off(self) -> bool:
        """Stop the container. Says whether it was running."""
        return docker.run("stop", "-t", "3", self.name).returncode == 0

    def exec(self, *args: str) -> list[str]:
        """The command that runs args in the container."""
        return [*docker.command(), "exec", self.name, *args]

    def _mounts(self) -> dict[str, str]:
        """The mounts of the running container by destination, none if it is off."""
        result = docker.run(
            "inspect",
            "--format",
            "{{if .State.Running}}{{range .Mounts}}{{.Destination}}={{.Source}}\n{{end}}{{end}}",
            self.name,
        )
        lines = result.stdout.split() if result.returncode == 0 else []
        return dict(line.split("=", 1) for line in lines)


def _each(option: str, values) -> list[str]:
    """The option before each of the values."""
    return [argument for value in values for argument in (option, value)]
