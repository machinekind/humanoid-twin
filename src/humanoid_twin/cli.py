"""The humanoid-twin command.

Each command imports its program when it runs. On macOS only view runs on the
Mac, and the other programs need Linux libraries that are not there.
"""

import sys
from typing import TYPE_CHECKING

import click

from humanoid_twin.programs import Refused

if TYPE_CHECKING:
    from collections.abc import Callable


def _run(program: Callable[..., None], *args) -> None:
    """Run a program and show why it refuses to run as an error."""
    try:
        program(*args)
    except Refused as e:
        raise click.ClickException(str(e)) from e


def _linux(task: str) -> None:
    """Refuse a command that needs Linux on macOS, where the pixi task runs it in the VM."""
    if sys.platform == "darwin":
        raise click.ClickException(f"on macOS this runs in the Linux VM; run it with pixi run {task}")


@click.group()
def main() -> None:
    """Virtual twin of the Czesio humanoid."""


@main.command("run")
def run_command() -> None:
    """Run the twin for the robot software to drive, until Ctrl+C or stop."""
    _linux("twin")
    from humanoid_twin.programs import twin

    _run(twin.run, click.echo)


@main.command("view")
def view_command() -> None:
    """Show the running twin."""
    from humanoid_twin.programs import view

    _run(view.run)


@main.command("robot")
@click.option("--policy", default="default", show_default=True, help="Policy configuration of roboparty_deploy.")
@click.option("--verbose", is_flag=True, help="Show the whole log of the robot software.")
def robot_command(policy: str, verbose: bool) -> None:
    """Run the robot computer with the robot software, which drives the running twin, until Ctrl+C.

    The robot software starts again whenever it ends, for example after a
    safety stop. Ctrl+C stops it and switches off the robot computer.
    """
    _linux("robot")
    from humanoid_twin.programs import robot

    _run(robot.run, policy, verbose, click.echo)


@main.command("relay", hidden=True)
def relay_command() -> None:
    """Pass the state of the running twin to a view on macOS, through stdin and stdout."""
    from humanoid_twin.programs import relay

    _run(relay.run)


@main.command("pad")
def pad_command() -> None:
    """Drive a virtual gamepad with keys held in this terminal, until Esc or Ctrl+C."""
    _linux("pad")
    from humanoid_twin.programs import pad

    _run(pad.run)


@main.command("stop")
def stop_command() -> None:
    """Stop the running twin and switch off the robot computer."""
    _linux("stop")
    from humanoid_twin.programs import twin

    _run(twin.stop, click.echo)


@main.group()
def can() -> None:
    """The virtual CAN buses, one vcan interface per bus of robot.yaml.

    They live in the running kernel, so a reboot removes them.
    """


@can.command()
def up() -> None:
    """Create the buses. Changes nothing if any name is taken."""
    _linux("can-up")
    from humanoid_twin.programs import buses

    _run(buses.create, click.echo)


@can.command()
def down() -> None:
    """Remove the buses. Leaves interfaces of the same names that are not vcan."""
    _linux("can-down")
    from humanoid_twin.programs import buses

    _run(buses.remove, click.echo)
