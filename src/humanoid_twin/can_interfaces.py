"""Create, remove or list the virtual CAN buses between the twin and the robot software.

Each bus of robot.yaml becomes a vxcan pair: the robot software uses the bus
name, such as can0, and the twin listens on twin_can0. Creating and removing
needs root. The buses live only in the running kernel, so a reboot removes
them.

    python -m humanoid_twin.can_interfaces up|down|status [--robot-yaml PATH]
"""

import argparse
import os
import sys
from pathlib import Path

from pyroute2 import IPRoute

from humanoid_twin import joints

PREFIX = "twin_"
ROBOT_YAML = Path(__file__).resolve().parents[2] / ".cache/robot.yaml"


def _kind(ip: IPRoute, name: str) -> str | None:
    """The link kind of an interface, "" for one without a kind, None if it does not exist."""
    links = ip.get_links(ifname=name)
    if not links:
        return None
    info = links[0].get_attr("IFLA_LINKINFO")
    return info.get_attr("IFLA_INFO_KIND") if info else ""


def up(ip: IPRoute, buses: list[str]) -> None:
    taken = [name for bus in buses for name in (bus, PREFIX + bus) if _kind(ip, name) is not None]
    if taken:
        sys.exit(f"Not changed: {', '.join(taken)} already exist. Remove them first.")
    for bus in buses:
        ip.link("add", ifname=PREFIX + bus, kind="vxcan")
        (twin,) = ip.get_links(ifname=PREFIX + bus)
        ip.link("set", index=twin.get_attr("IFLA_LINK"), ifname=bus)
        ip.link("set", ifname=PREFIX + bus, state="up")
        ip.link("set", ifname=bus, state="up")
        print(f"created {bus} <-> {PREFIX}{bus}")


def down(ip: IPRoute, buses: list[str]) -> None:
    for bus in buses:
        kind = _kind(ip, PREFIX + bus)
        if kind == "vxcan":
            ip.link("del", ifname=PREFIX + bus)  # removes the peer too
            print(f"removed {bus} <-> {PREFIX}{bus}")
        elif kind is not None:
            print(f"left {PREFIX}{bus} alone: it is not a vxcan interface")


def status(ip: IPRoute, buses: list[str]) -> None:
    for bus in buses:
        state = "present" if _kind(ip, PREFIX + bus) == "vxcan" else "absent"
        print(f"{bus} <-> {PREFIX}{bus}: {state}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["up", "down", "status"])
    parser.add_argument("--robot-yaml", type=Path, default=ROBOT_YAML)
    args = parser.parse_args()
    buses = list(dict.fromkeys(m.bus for m in joints.load(args.robot_yaml).motors))
    if args.action != "status" and os.geteuid() != 0:
        sys.exit(f"{args.action} changes the network interfaces and needs root.")
    with IPRoute() as ip:
        {"up": up, "down": down, "status": status}[args.action](ip, buses)


if __name__ == "__main__":
    main()
