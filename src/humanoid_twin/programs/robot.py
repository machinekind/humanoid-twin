"""The robot computer with the robot software, which drives the running twin."""

import signal
import subprocess
from typing import TYPE_CHECKING

from pyroute2 import IPRoute

from humanoid_twin import paths
from humanoid_twin.description import robot_config
from humanoid_twin.devices import vcan
from humanoid_twin.programs import NO_TWIN, Refused
from humanoid_twin.robot_computer import log
from humanoid_twin.robot_computer.computer import RobotComputer
from humanoid_twin.robot_computer.software import RobotSoftware
from humanoid_twin.session import Session

if TYPE_CHECKING:
    from collections.abc import Callable

    from humanoid_twin.robot_computer.runtime import Runtime


def run(runtime: Runtime, policy: str, verbose: bool, echo: Callable[[str], None]) -> None:
    """Run the robot software until Ctrl+C, then switch off the robot computer.

    It shows the events of the log of the robot software, or the whole log if
    verbose.
    """
    session = Session()
    if session.running_pid() is None:
        raise Refused(NO_TWIN)
    _require_buses()
    try:
        runtime.prepare()
    except subprocess.CalledProcessError as e:
        raise Refused(f"could not build {runtime.image}") from e
    computer = RobotComputer(runtime=runtime)
    software = RobotSoftware(computer, policy)
    try:
        computer.switch_on(session.imu_link.resolve())
    except RuntimeError as e:
        raise Refused(f"the robot computer did not start: {e}") from e
    if software.running():
        raise Refused("the robot software already runs")
    try:
        software.supervise(
            echo if verbose else _events(echo), on_restart=lambda: echo("robot software stopped, starting it again")
        )
        echo("the robot computer was switched off")
    except KeyboardInterrupt:
        # pixi passes Ctrl+C on as a second SIGINT, which must not cut the shutdown short.
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        software.stop()
        computer.switch_off()
        echo("switched off the robot computer")


def _require_buses() -> None:
    with IPRoute() as ip:
        present = vcan.present(ip, robot_config.load(paths.ROBOT_YAML).buses)
    missing = [bus for bus, exists in present.items() if not exists]
    if missing:
        raise Refused(f"{', '.join(missing)} missing; create the buses with humanoid-twin can up")


def _events(echo: Callable[[str], None]) -> Callable[[str], None]:
    """What passes the events of the log lines on to echo."""

    def show(line: str) -> None:
        if event := log.event(line):
            echo(event)

    return show
