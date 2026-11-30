"""The twin, which the robot software drives."""

import contextlib
import signal
from typing import TYPE_CHECKING

from humanoid_twin import paths
from humanoid_twin.description import model as body_model
from humanoid_twin.description import robot_config
from humanoid_twin.devices.damiao.bus import MotorBus
from humanoid_twin.devices.damiao.motor import Motor
from humanoid_twin.devices.hipnuc import Imu
from humanoid_twin.devices.pty import PseudoTerminal
from humanoid_twin.events import HardwareEvents
from humanoid_twin.programs import Refused
from humanoid_twin.robot_computer.computer import RobotComputer
from humanoid_twin.session import Session, Sharing, TwinAlreadyRunning
from humanoid_twin.simulation.actuation import Actuation
from humanoid_twin.simulation.body import Body
from humanoid_twin.simulation.loop import RealTimeLoop
from humanoid_twin.simulation.twin import Twin

if TYPE_CHECKING:
    from collections.abc import Callable

STOP_TIMEOUT = 10.0


def run(echo: Callable[[str], None]) -> None:
    """Run the twin until Ctrl+C or SIGTERM."""
    session = Session()
    config = robot_config.load(paths.ROBOT_YAML)
    model = body_model.load()
    body = Body(model)
    motors = [Motor(m.model) for m in config.motors]
    twin = Twin(body, Actuation(config), motors)
    try:
        hosting = session.host(model)
        with hosting as state, MotorBus.open(config, motors) as bus, PseudoTerminal(session.imu_link) as imu_port:
            echo(f"IMU on {imu_port.path}")
            events = HardwareEvents(echo, body, motors, bus, RobotComputer().is_on)
            loop = RealTimeLoop(twin, [bus, Imu(imu_port, body), Sharing(state, body), events])
            signal.signal(signal.SIGTERM, lambda *_: loop.stop())
            with contextlib.suppress(KeyboardInterrupt):
                loop.run()
    except TwinAlreadyRunning as e:
        raise Refused(f"a twin already runs as process {e}; stop it with humanoid-twin stop") from e


def stop(echo: Callable[[str], None]) -> None:
    """Stop the running twin and switch off the robot computer."""
    if RobotComputer().switch_off():
        echo("switched off the robot computer")
    try:
        pid = Session().stop(timeout=STOP_TIMEOUT)
    except TimeoutError as e:
        raise Refused(str(e)) from e
    echo("no twin is running" if pid is None else f"stopped the twin, process {pid}")
