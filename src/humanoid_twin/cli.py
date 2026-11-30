"""The humanoid-twin command."""

import contextlib
import functools
import os
import signal
from collections.abc import Callable

import click
import mujoco
from pyroute2 import IPRoute

from humanoid_twin import paths, viewer
from humanoid_twin.description import model as body_model
from humanoid_twin.description import robot_config
from humanoid_twin.devices import vcan as can_interfaces
from humanoid_twin.devices.damiao.bus import MotorBus
from humanoid_twin.devices.damiao.motor import Motor
from humanoid_twin.devices.hipnuc import Imu
from humanoid_twin.devices.pty import PseudoTerminal
from humanoid_twin.events import HardwareEvents
from humanoid_twin.pad import gamepad
from humanoid_twin.pad.controller import Controller
from humanoid_twin.pad.terminal import Terminal, UnsupportedTerminal
from humanoid_twin.robot_computer import log
from humanoid_twin.robot_computer.computer import RobotComputer
from humanoid_twin.robot_computer.software import RobotSoftware
from humanoid_twin.session import Session, SharedState, Sharing, TwinAlreadyRunning, TwinNotRunning
from humanoid_twin.simulation.actuation import Actuation
from humanoid_twin.simulation.body import Body
from humanoid_twin.simulation.loop import RealTimeLoop
from humanoid_twin.simulation.twin import Twin

SESSION = Session()
NO_TWIN = "no twin is running; start it with humanoid-twin run"


@functools.cache
def _config() -> robot_config.RobotConfig:
    return robot_config.load(paths.ROBOT_YAML)


@functools.cache
def _model() -> mujoco.MjModel:
    return body_model.load()

@click.group()
def main() -> None:
    """Virtual twin of the Czesio humanoid."""


@main.command()
def run() -> None:
    """Run the twin for the robot software to drive, until Ctrl+C or stop."""
    config = _config()
    model = _model()
    body = Body(model)
    motors = [Motor(m.model) for m in config.motors]
    twin = Twin(body, Actuation(config), motors)
    try:
        hosting = SESSION.host(model)
        with hosting as state, MotorBus.open(config, motors) as bus, PseudoTerminal(SESSION.imu_link) as imu_port:
            click.echo(f"IMU on {imu_port.path}")
            events = HardwareEvents(click.echo, body, motors, bus, RobotComputer().is_on)
            loop = RealTimeLoop(twin, [bus, Imu(imu_port, body), Sharing(state, body), events])
            signal.signal(signal.SIGTERM, lambda *_: loop.stop())
            with contextlib.suppress(KeyboardInterrupt):
                loop.run()
    except TwinAlreadyRunning as e:
        raise click.ClickException(f"a twin already runs as process {e}; stop it with humanoid-twin stop") from e


@main.command()
def view() -> None:
    """Show the running twin."""
    viewer.watch(_model(), _attach(), lambda: SESSION.running_pid() is not None)


def _attach() -> SharedState:
    try:
        return SESSION.attach(_model())
    except TwinNotRunning as e:
        raise click.ClickException(NO_TWIN) from e


@main.command()
@click.option("--policy", default="default", show_default=True, help="Policy configuration of roboparty_deploy.")
@click.option("--verbose", is_flag=True, help="Show the whole log of the robot software.")
def robot(policy: str, verbose: bool) -> None:
    """Run the robot computer with the robot software, which drives the running twin, until Ctrl+C.

    The robot software starts again whenever it ends, for example after a
    safety stop. Ctrl+C stops it and switches off the robot computer.
    """
    _require_twin()
    _require_buses()
    computer = RobotComputer()
    software = RobotSoftware(computer, policy)
    _switch_on(computer)
    if software.running():
        raise click.ClickException("the robot software already runs")
    try:
        software.supervise(
            _log_printer(verbose), on_restart=lambda: click.echo("robot software stopped, starting it again")
        )
        click.echo("the robot computer was switched off")
    except KeyboardInterrupt:
        # pixi passes Ctrl+C on as a second SIGINT, which must not cut the shutdown short.
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        software.stop()
        computer.switch_off()
        click.echo("switched off the robot computer")


def _require_twin() -> None:
    if SESSION.running_pid() is None:
        raise click.ClickException(NO_TWIN)


def _require_buses() -> None:
    with IPRoute() as ip:
        present = can_interfaces.present(ip, _config().buses)
    missing = [bus for bus, exists in present.items() if not exists]
    if missing:
        raise click.ClickException(f"{', '.join(missing)} missing; create the buses with humanoid-twin can up")


def _switch_on(computer: RobotComputer) -> None:
    try:
        computer.switch_on(SESSION.imu_link.resolve())
    except RuntimeError as e:
        raise click.ClickException(f"the robot computer did not start: {e}") from e


def _log_printer(verbose: bool) -> Callable[[str], None]:
    def show(line: str) -> None:
        shown = line if verbose else log.event(line)
        if shown:
            click.echo(shown)

    return show


def _switch_harness() -> str:
    """Switch the harness of the running twin and say what it is now."""
    try:
        state = SESSION.attach(_model())
    except TwinNotRunning:
        return "no twin is running"
    state.harness = not state.harness
    return "harness on" if state.harness else "harness off"


@main.command()
def pad() -> None:
    """Drive a virtual gamepad with keys held in this terminal, until Esc or Ctrl+C."""
    if not gamepad.accessible():
        raise click.ClickException(
            "the pad needs write access to /dev/uinput; sudo chown $USER /dev/uinput grants it until the next reboot"
        )
    try:
        with gamepad.Gamepad() as device, Terminal() as terminal:
            Controller(device, terminal, _switch_harness).run()
    except UnsupportedTerminal as e:
        raise click.ClickException(str(e)) from e
    except KeyboardInterrupt:
        pass


@main.command()
def stop() -> None:
    """Stop the running twin and switch off the robot computer."""
    if RobotComputer().switch_off():
        click.echo("switched off the robot computer")
    try:
        pid = SESSION.stop(timeout=10.0)
    except TimeoutError as e:
        raise click.ClickException(str(e)) from e
    click.echo("no twin is running" if pid is None else f"stopped the twin, process {pid}")


@main.group()
@click.pass_context
def can(ctx: click.Context) -> None:
    """The virtual CAN buses, one vcan interface per bus of robot.yaml.

    They live in the running kernel, so a reboot removes them.
    """
    ctx.obj = _config().buses


def _need_root() -> None:
    if os.geteuid() != 0:
        raise click.ClickException("changing the network interfaces needs root")


@can.command()
@click.pass_obj
def up(buses: list[str]) -> None:
    """Create the buses. Changes nothing if any name is taken."""
    _need_root()
    with IPRoute() as ip:
        try:
            can_interfaces.up(ip, buses)
        except can_interfaces.NamesTaken as e:
            raise click.ClickException(f"not changed: {', '.join(e.args[0])} already exist") from e
    click.echo(f"created {', '.join(buses)}")


@can.command()
@click.pass_obj
def down(buses: list[str]) -> None:
    """Remove the buses. Leaves interfaces of the same names that are not vcan."""
    _need_root()
    with IPRoute() as ip:
        for name in can_interfaces.down(ip, buses):
            click.echo(f"left {name} alone: it is not a vcan interface")
