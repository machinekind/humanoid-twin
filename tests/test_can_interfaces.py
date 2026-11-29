"""Creating and removing the vxcan pairs, which `pixi run test-can` runs as
root in a network namespace of its own."""

import os
import subprocess

import pytest
from pyroute2 import IPRoute

from humanoid_twin import can_interfaces

BUSES = ["can0", "can1"]

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason="needs root; run pixi run test-can")


@pytest.fixture
def ip():
    with IPRoute() as ip:
        yield ip
        for name in ("twin_can0", "twin_can1", "can0"):
            subprocess.run(["ip", "link", "del", name], capture_output=True)


def names(ip):
    return {link.get_attr("IFLA_IFNAME") for link in ip.get_links()}


def test_up_and_down(ip):
    can_interfaces.up(ip, BUSES)
    assert {"can0", "can1", "twin_can0", "twin_can1"} <= names(ip)
    can_interfaces.down(ip, BUSES)
    assert not {"can0", "can1", "twin_can0", "twin_can1"} & names(ip)


def test_up_refuses_when_a_name_is_taken(ip):
    ip.link("add", ifname="can0", kind="vcan")
    with pytest.raises(SystemExit):
        can_interfaces.up(ip, BUSES)
    assert "twin_can1" not in names(ip)


def test_down_leaves_other_interfaces_alone(ip):
    ip.link("add", ifname="twin_can0", kind="vcan")
    can_interfaces.down(ip, BUSES)
    assert "twin_can0" in names(ip)
