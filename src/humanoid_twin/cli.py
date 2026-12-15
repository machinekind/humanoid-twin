"""The humanoid-twin command."""

from typing import TYPE_CHECKING

import click

from humanoid_twin.programs import Refused, buses, pad, robot, twin, view
from humanoid_twin.robot_computer.runtime import RUNTIMES

if TYPE_CHECKING:
    from collections.abc import Callable


runtime_option = click.option("--runtime", type=click.Choice(RUNTIMES), default="upstream", show_default=True)


def _run(program: Callable[..., None], *args) -> None:
    """Run a program and show why it refuses to run as an error."""
    try:
        program(*args)
    except Refused as e:
        raise click.ClickException(str(e)) from e


@click.group()
def main() -> None:
    """Virtual twin of the Czesio humanoid."""


@main.command("run")
def run_command() -> None:
    """Run the twin for the robot software to drive, until Ctrl+C or stop."""
    _run(twin.run, click.echo)


@main.command("view")
def view_command() -> None:
    """Show the running twin."""
    _run(view.run)


@main.command("robot")
@runtime_option
@click.option("--policy", default="default", show_default=True, help="Policy configuration of roboparty_deploy.")
@click.option("--verbose", is_flag=True, help="Show the whole log of the robot software.")
def robot_command(runtime: str, policy: str, verbose: bool) -> None:
    """Run the robot computer with the robot software, which drives the running twin, until Ctrl+C.

    The robot software starts again whenever it ends, for example after a
    safety stop. Ctrl+C stops it and switches off the robot computer.
    """
    _run(robot.run, RUNTIMES[runtime], policy, verbose, click.echo)


@main.command("pad")
def pad_command() -> None:
    """Drive a virtual gamepad with keys held in this terminal, until Esc or Ctrl+C."""
    _run(pad.run)


@main.command("stop")
def stop_command() -> None:
    """Stop the running twin and switch off the robot computer."""
    _run(twin.stop, click.echo)


@main.group()
def can() -> None:
    """The virtual CAN buses, one vcan interface per bus of robot.yaml.

    They live in the running kernel, so a reboot removes them.
    """


@can.command()
def up() -> None:
    """Create the buses. Changes nothing if any name is taken."""
    _run(buses.create, click.echo)


@can.command()
def down() -> None:
    """Remove the buses. Leaves interfaces of the same names that are not vcan."""
    _run(buses.remove, click.echo)
