"""Create, remove or list the virtual CAN buses between the twin and the robot software.

Each bus of robot.yaml, such as can0, becomes a vcan interface of the same
name. The robot software and the twin both open it, and each receives the
frames the other sends. Creating and removing needs root. The buses live only
in the running kernel, so a reboot removes them.

    python -m humanoid_twin.can_interfaces up|down|status [--robot-yaml PATH]
"""

import argparse
import os
import sys
from pathlib import Path

from pyroute2 import IPRoute

from humanoid_twin import joints

ROBOT_YAML = Path(__file__).resolve().parents[2] / ".cache/robot.yaml"


def _kind(ip: IPRoute, name: str) -> str | None:
    """The link kind of an interface, "" for one without a kind, None if it does not exist."""
    links = ip.get_links(ifname=name)
    if not links:
        return None
    info = links[0].get_attr("IFLA_LINKINFO")
    return info.get_attr("IFLA_INFO_KIND") if info else ""


def up(ip: IPRoute, buses: list[str]) -> None:
    taken = [bus for bus in buses if _kind(ip, bus) is not None]
    if taken:
        sys.exit(f"Not changed: {', '.join(taken)} already exist. Remove them first.")
    for bus in buses:
        ip.link("add", ifname=bus, kind="vcan")
        ip.link("set", ifname=bus, state="up")
        print(f"created {bus}")


def down(ip: IPRoute, buses: list[str]) -> None:
    for bus in buses:
        kind = _kind(ip, bus)
        if kind == "vcan":
            ip.link("del", ifname=bus)
            print(f"removed {bus}")
        elif kind is not None:
            print(f"left {bus} alone: it is not a vcan interface")


def status(ip: IPRoute, buses: list[str]) -> None:
    for bus in buses:
        print(f"{bus}: {'present' if _kind(ip, bus) == 'vcan' else 'absent'}")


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
