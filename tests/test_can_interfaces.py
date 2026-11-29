"""Creating and removing the vcan buses, which `pixi run test-all` runs as
root in a network namespace of its own."""

import os
import subprocess

import pytest
from pyroute2 import IPRoute

from humanoid_twin import can_interfaces

BUSES = ["can0", "can1"]

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason="needs root; run pixi run test-all")


@pytest.fixture
def ip():
    with IPRoute() as ip:
        yield ip
        for name in BUSES:
            subprocess.run(["ip", "link", "del", name], capture_output=True)


def names(ip):
    return {link.get_attr("IFLA_IFNAME") for link in ip.get_links()}


def test_up_and_down(ip):
    can_interfaces.up(ip, BUSES)
    assert set(BUSES) <= names(ip)
    can_interfaces.down(ip, BUSES)
    assert not set(BUSES) & names(ip)


def test_up_refuses_when_a_name_is_taken(ip):
    ip.link("add", ifname="can0", kind="dummy")
    with pytest.raises(can_interfaces.NamesTaken):
        can_interfaces.up(ip, BUSES)
    assert "can1" not in names(ip)


def test_down_leaves_other_interfaces_alone(ip):
    ip.link("add", ifname="can0", kind="dummy")
    assert can_interfaces.down(ip, BUSES) == ["can0"]
    assert "can0" in names(ip)
