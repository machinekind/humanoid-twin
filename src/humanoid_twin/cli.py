"""The humanoid-twin command."""

import contextlib
import functools
import os
import signal
import subprocess
from pathlib import Path

import click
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
from humanoid_twin.robot_computer import computer as robot_software
from humanoid_twin.session import Session, Sharing, TwinAlreadyRunning, TwinNotRunning
from humanoid_twin.simulation.actuation import Actuation
from humanoid_twin.simulation.body import Body
from humanoid_twin.simulation.loop import RealTimeLoop
from humanoid_twin.simulation.twin import Twin

SESSION = Session()

robot_yaml_option = click.option(
    "--robot-yaml",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=paths.ROBOT_YAML,
    show_default=True,
    help="robot.yaml of roboparty_deploy.",
)


@click.group()
def main() -> None:
    """Virtual twin of the Czesio humanoid."""


@main.command()
@robot_yaml_option
def run(robot_yaml: Path) -> None:
    """Run the twin for the robot software to drive, until Ctrl+C or stop."""
    config = robot_config.load(robot_yaml)
    model = body_model.load()
    body = Body(model)
    motors = [Motor(m.model) for m in config.motors]
    twin = Twin(body, Actuation(config), motors)
    try:
        hosting = SESSION.host(model)
        with hosting as state, MotorBus.open(config, motors) as bus, PseudoTerminal(SESSION.imu_link) as imu_port:
            click.echo(f"IMU on {imu_port.path}")
            events = HardwareEvents(click.echo, body, motors, bus, robot_software.computer_on)
            loop = RealTimeLoop(twin, [bus, Imu(imu_port, body), Sharing(state, body), events])
            signal.signal(signal.SIGTERM, lambda *_: loop.stop())
            with contextlib.suppress(KeyboardInterrupt):
                loop.run()
    except TwinAlreadyRunning as e:
        raise click.ClickException(f"a twin already runs as process {e}; stop it with humanoid-twin stop") from e


@main.command()
def view() -> None:
    """Show the running twin."""
    model = body_model.load()
    viewer.watch(model, _attach(model), lambda: SESSION.running_pid() is not None)


def _attach(model):
    try:
        return SESSION.attach(model)
    except TwinNotRunning as e:
        raise click.ClickException("no twin is running; start it with humanoid-twin run") from e


@main.command()
@click.option("--policy", default="default", show_default=True, help="Policy configuration of roboparty_deploy.")
@click.option("--verbose", is_flag=True, help="Show the whole log of the container.")
def robot(policy: str, verbose: bool) -> None:
    """Run the robot computer with the robot software, which drives the running twin, until Ctrl+C.

    The robot software starts again whenever it ends, for example after a
    safety stop. Ctrl+C stops it and switches off the robot computer.
    """
    if SESSION.running_pid() is None:
        raise click.ClickException("no twin is running; start it with humanoid-twin run")
    with IPRoute() as ip:
        missing = [bus for bus, exists in can_interfaces.present(ip, ["can0", "can1", "can2", "can3"]).items() if not exists]
    if missing:
        raise click.ClickException(f"{', '.join(missing)} missing; create the buses with humanoid-twin can up")
    try:
        robot_software.switch_on(SESSION.imu_link.resolve())
    except RuntimeError as e:
        raise click.ClickException(f"the robot computer did not start: {e}") from e
    if robot_software.software_running():
        raise click.ClickException("the robot software already runs")
    try:
        while True:
            process = subprocess.Popen(
                robot_software.software(policy), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
            )
            for line in process.stdout:
                shown = line.rstrip() if verbose else robot_software.event(line)
                if shown:
                    click.echo(shown)
            process.wait()
            if not robot_software.computer_running():
                click.echo("the robot computer was switched off")
                return
            click.echo("robot software stopped, starting it again")
    except KeyboardInterrupt:
        # pixi passes Ctrl+C on as a second SIGINT, which must not cut the shutdown short.
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        robot_software.stop_software()
        process.wait()
        robot_software.switch_off()
        click.echo("switched off the robot computer")


@functools.cache
def _body_model():
    return body_model.load()


def _switch_harness() -> str:
    """Switch the harness of the running twin and say what it is now."""
    try:
        state = SESSION.attach(_body_model())
    except TwinNotRunning:
        return "no twin is running"
    state.harness = not state.harness
    return "harness on" if state.harness else "harness off"


@main.command()
def pad() -> None:
    """Drive a virtual gamepad with keys held in this terminal, until Esc or Ctrl+C."""
    from humanoid_twin.pad import gamepad as virtual_pad
    from humanoid_twin.pad import keyboard

    if not virtual_pad.accessible():
        raise click.ClickException(
            "the pad needs write access to /dev/uinput; sudo chown $USER /dev/uinput grants it until the next reboot"
        )
    device = virtual_pad.Pad()
    try:
        keyboard.drive(device, _switch_harness)
    except RuntimeError as e:
        raise click.ClickException(str(e)) from e
    except KeyboardInterrupt:
        pass
    finally:
        device.close()


@main.command()
@click.option("--timeout", default=10.0, show_default=True, help="Seconds to wait for the twin to exit.")
def stop(timeout: float) -> None:
    """Stop the running twin and switch off the robot computer."""
    if robot_software.switch_off():
        click.echo("switched off the robot computer")
    try:
        pid = SESSION.stop(timeout)
    except TimeoutError as e:
        raise click.ClickException(str(e)) from e
    click.echo("no twin is running" if pid is None else f"stopped the twin, process {pid}")


@main.group()
@robot_yaml_option
@click.pass_context
def can(ctx: click.Context, robot_yaml: Path) -> None:
    """The virtual CAN buses, one vcan interface per bus of robot.yaml.

    They live in the running kernel, so a reboot removes them.
    """
    ctx.obj = robot_config.load(robot_yaml).buses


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


@can.command()
@click.pass_obj
def status(buses: list[str]) -> None:
    """Show which buses exist."""
    with IPRoute() as ip:
        for bus, exists in can_interfaces.present(ip, buses).items():
            click.echo(f"{bus}: {'present' if exists else 'absent'}")
