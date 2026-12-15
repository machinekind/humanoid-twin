"""A container that stands in for the robot computer.

It runs until it is switched off, whatever the robot software does. On the
host network, it finds the motors on the CAN buses of the twin. It gets the
IMU pseudo-terminal of the twin as /dev/ttyUSB0 and, for a gamepad,
/dev/input. While it runs, it touches a heartbeat file every second, which
tells the twin that it is on.
"""

import json
import time
from typing import TYPE_CHECKING

from humanoid_twin.paths import CACHE
from humanoid_twin.robot_computer import docker
from humanoid_twin.robot_computer.runtime import UPSTREAM

if TYPE_CHECKING:
    from pathlib import Path

    from humanoid_twin.robot_computer.runtime import Runtime

IMU = "/dev/ttyUSB0"
SHARED = "/run/humanoid-twin"  # where the heartbeat directory is in the container
STALE = 3.0  # seconds after which a heartbeat that stopped means the computer is off
CAPABILITIES = ("SYS_NICE", "NET_ADMIN", "IPC_LOCK")
# roboparty_deploy raises its own real-time priority limit to 99.
LIMITS = ("rtprio=99", "memlock=-1")
ENVIRONMENT = {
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
        runtime: Runtime = UPSTREAM,
    ):
        self.name = name
        self._runtime = runtime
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
        return self._running_container() is not None

    def switch_on(self, imu: Path) -> None:
        """Start the container, unless it already runs with this IMU terminal."""
        # A pseudo-terminal opens only through its own devpts, so it is mounted, not passed as a device.
        mounts = {IMU: str(imu), SHARED: str(self._heartbeat.parent)}
        container = self._running_container()
        if container:
            image = container["Config"]["Image"]
            if image != self._runtime.image:
                raise RuntimeError(f"{image} is running; stop it before switching to {self._runtime.image}")
            mounted = {mount["Destination"]: mount["Source"] for mount in container["Mounts"]}
            if mounts.items() <= mounted.items():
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
            "-e", f"RMW_IMPLEMENTATION={self._runtime.middleware}",
            *(GAMEPAD if self._gamepad else ()),
            self._runtime.image, "bash", "-c", beat,
        )  # fmt: skip
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip())

    def switch_off(self) -> bool:
        """Stop the container. Says whether it was running."""
        return docker.run("stop", "-t", "3", self.name).returncode == 0

    def exec(self, *args: str) -> list[str]:
        """The command that runs args in the container."""
        return [*docker.command(), "exec", self.name, *args]

    def _running_container(self) -> dict | None:
        result = docker.run("container", "inspect", self.name)
        if result.returncode != 0:
            return None
        container = json.loads(result.stdout)[0]
        return container if container["State"]["Running"] else None


def _each(option: str, values) -> list[str]:
    """The option before each of the values."""
    return [argument for value in values for argument in (option, value)]
