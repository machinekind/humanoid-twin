"""The humanoid-twin command."""

import contextlib
import functools
import os
import signal
import subprocess
import time
from pathlib import Path

import click
import mujoco
from pyroute2 import IPRoute

from humanoid_twin import paths, viewer
from humanoid_twin.description import model as twin_model
from humanoid_twin.description import robot_config as joints
from humanoid_twin.devices import vcan as can_interfaces
from humanoid_twin.devices.damiao.bus import CanLink
from humanoid_twin.devices.hipnuc import Imu
from humanoid_twin.events import Events
from humanoid_twin.robot_computer import computer as robot_software
from humanoid_twin.shared import SharedState
from humanoid_twin.simulation.twin import Twin

CACHE = paths.CACHE
PID_FILE = CACHE / "twin.pid"
STATE_FILE = CACHE / "twin.state"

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


def _twin(robot_yaml: Path) -> Twin:
    twin = Twin(twin_model.load(), joints.load(robot_yaml))
    mujoco.mj_resetDataKeyframe(twin.model, twin.data, 0)
    return twin


def _running_pid() -> int | None:
    """The process of the running twin, from the PID file."""
    try:
        pid = int(PID_FILE.read_text())
        command = Path(f"/proc/{pid}/cmdline").read_bytes()
    except (FileNotFoundError, ValueError):
        return None
    return pid if b"humanoid" in command else None


def _alive(pid: int) -> bool:
    """Whether the process exists and has not exited, as a zombie has."""
    try:
        status = Path(f"/proc/{pid}/status").read_text()
    except FileNotFoundError:
        return False
    return "State:\tZ" not in status


@contextlib.contextmanager
def _only_twin(twin: Twin):
    """Record the twin in the PID file, and let SIGTERM stop it."""
    pid = _running_pid()
    if pid is not None:
        raise click.ClickException(f"a twin already runs as process {pid}; stop it with humanoid-twin stop")
    PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(str(os.getpid()))
    signal.signal(signal.SIGTERM, lambda *_: setattr(twin, "stopping", True))
    try:
        yield
    finally:
        PID_FILE.unlink(missing_ok=True)


@main.command()
@robot_yaml_option
@click.option(
    "--imu",
    type=click.Path(dir_okay=False, path_type=Path),
    default=CACHE / "ttyIMU",
    show_default=True,
    help="Symlink to the pseudo-terminal of the IMU.",
)
def run(robot_yaml: Path, imu: Path) -> None:
    """Run the twin for the robot software to drive, until Ctrl+C or stop."""
    twin = _twin(robot_yaml)
    with _only_twin(twin):
        state = SharedState(STATE_FILE, twin.model, create=True)
        state.eq_active[:] = twin.data.eq_active
        link = CanLink(twin.config, twin.motors)
        port = Imu(imu)
        click.echo(f"IMU on {port.path}")
        try:
            twin.run(link, port, state, Events(twin, link, click.echo, robot_software.computer_on))
        finally:
            port.close()
            link.close()
            STATE_FILE.unlink(missing_ok=True)


@main.command()
def view() -> None:
    """Show the running twin."""
    if _running_pid() is None:
        raise click.ClickException("no twin is running; start it with humanoid-twin run")
    model = twin_model.load()
    viewer.watch(model, SharedState(STATE_FILE, model, create=False), lambda: _running_pid() is not None)


@main.command()
@click.option("--policy", default="default", show_default=True, help="Policy configuration of roboparty_deploy.")
@click.option("--verbose", is_flag=True, help="Show the whole log of the container.")
def robot(policy: str, verbose: bool) -> None:
    """Run the robot computer with the robot software, which drives the running twin, until Ctrl+C.

    The robot software starts again whenever it ends, for example after a
    safety stop. Ctrl+C stops it and switches off the robot computer.
    """
    if _running_pid() is None:
        raise click.ClickException("no twin is running; start it with humanoid-twin run")
    with IPRoute() as ip:
        missing = [bus for bus, exists in can_interfaces.present(ip, ["can0", "can1", "can2", "can3"]).items() if not exists]
    if missing:
        raise click.ClickException(f"{', '.join(missing)} missing; create the buses with humanoid-twin can up")
    try:
        robot_software.switch_on((CACHE / "ttyIMU").resolve())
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
def _model() -> mujoco.MjModel:
    return twin_model.load()


def _switch_harness() -> str:
    """Switch the harness of the running twin and say what it is now."""
    if _running_pid() is None or not STATE_FILE.exists():
        return "no twin is running"
    model = _model()
    state = SharedState(STATE_FILE, model, create=False)
    harness = model.equality(twin_model.HARNESS).id
    state.eq_active[harness] = 0.0 if state.eq_active[harness] else 1.0
    return "harness on" if state.eq_active[harness] else "harness off"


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
    pid = _running_pid()
    if pid is None:
        click.echo("no twin is running")
        return
    os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + timeout
    while _alive(pid):
        if time.monotonic() > deadline:
            raise click.ClickException(f"process {pid} did not stop within {timeout} s")
        time.sleep(0.1)
    click.echo(f"stopped the twin, process {pid}")


@main.group()
@robot_yaml_option
@click.pass_context
def can(ctx: click.Context, robot_yaml: Path) -> None:
    """The virtual CAN buses, one vcan interface per bus of robot.yaml.

    They live in the running kernel, so a reboot removes them.
    """
    ctx.obj = list(dict.fromkeys(m.bus for m in joints.load(robot_yaml).motors))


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
