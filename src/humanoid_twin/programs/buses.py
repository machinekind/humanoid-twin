"""The virtual CAN buses, one vcan interface per bus of robot.yaml."""

import os
from typing import TYPE_CHECKING

from pyroute2 import IPRoute

from humanoid_twin import paths
from humanoid_twin.description import robot_config
from humanoid_twin.devices import vcan
from humanoid_twin.programs import Refused

if TYPE_CHECKING:
    from collections.abc import Callable

NO_VCAN_MODULE = "the kernel has no vcan module; install the package of your distribution that provides it"


def create(echo: Callable[[str], None]) -> None:
    """Create the buses, unless any name is taken."""
    buses = _buses()
    with IPRoute() as ip:
        try:
            vcan.up(ip, buses)
        except vcan.NamesTaken as e:
            raise Refused(f"not changed: {', '.join(e.args[0])} already exist") from e
        except vcan.NoVcanModule as e:
            raise Refused(NO_VCAN_MODULE) from e
    echo(f"created {', '.join(buses)}")


def remove(echo: Callable[[str], None]) -> None:
    """Remove the buses, but not interfaces of the same names that are not vcan."""
    buses = _buses()
    with IPRoute() as ip:
        for name in vcan.down(ip, buses):
            echo(f"left {name} alone: it is not a vcan interface")


def _buses() -> list[str]:
    if os.geteuid() != 0:
        raise Refused("changing the network interfaces needs root")
    return robot_config.load(paths.ROBOT_YAML).buses
