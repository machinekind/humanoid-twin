"""The virtual CAN buses that the robot software and the twin share.

Each bus of robot.yaml, such as can0, becomes a vcan interface of the same
name. The robot software and the twin both open it, and each receives the
frames the other sends. Creating and removing needs root. The buses live only
in the running kernel, so a reboot removes them.
"""

import errno
from typing import TYPE_CHECKING

from pyroute2 import NetlinkError

if TYPE_CHECKING:
    from pyroute2 import IPRoute


class NamesTaken(Exception):
    """Interfaces with the bus names exist already."""


class NoVcanModule(Exception):
    """The kernel cannot load the vcan module."""


def _kind(ip: IPRoute, name: str) -> str | None:
    """The link kind of an interface, "" for one without a kind, None if it does not exist."""
    links = ip.get_links(ifname=name)
    if not links:
        return None
    info = links[0].get_attr("IFLA_LINKINFO")
    return info.get_attr("IFLA_INFO_KIND") if info else ""


def up(ip: IPRoute, buses: list[str]) -> None:
    """Create a vcan interface for each bus, or none if any name is taken."""
    taken = [bus for bus in buses if _kind(ip, bus) is not None]
    if taken:
        raise NamesTaken(taken)
    for bus in buses:
        try:
            ip.link("add", ifname=bus, kind="vcan")
        except NetlinkError as e:
            if e.code == errno.EOPNOTSUPP:
                raise NoVcanModule from e
            raise
        ip.link("set", ifname=bus, state="up")


def down(ip: IPRoute, buses: list[str]) -> list[str]:
    """Remove the vcan interfaces of the buses and return the names of the
    interfaces left alone because they are not vcan."""
    foreign = []
    for bus in buses:
        kind = _kind(ip, bus)
        if kind == "vcan":
            ip.link("del", ifname=bus)
        elif kind is not None:
            foreign.append(bus)
    return foreign


def present(ip: IPRoute, buses: list[str]) -> dict[str, bool]:
    return {bus: _kind(ip, bus) == "vcan" for bus in buses}
