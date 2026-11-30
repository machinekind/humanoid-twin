import errno

import pytest
from pyroute2 import NetlinkError

from humanoid_twin.devices import vcan


class FakeIPRoute:
    """No interfaces exist, and adding one fails with the error given."""

    def __init__(self, error: int | None = None):
        self._error = error
        self.added = []

    def get_links(self, ifname):
        return []

    def link(self, command, ifname, **_):
        if command == "add":
            if self._error is not None:
                raise NetlinkError(self._error)
            self.added.append(ifname)


def test_up_creates_every_bus():
    ip = FakeIPRoute()
    vcan.up(ip, ["can0", "can1"])
    assert ip.added == ["can0", "can1"]


def test_a_kernel_without_the_vcan_module_is_reported():
    with pytest.raises(vcan.NoVcanModule):
        vcan.up(FakeIPRoute(errno.EOPNOTSUPP), ["can0"])


def test_other_netlink_errors_pass_through():
    with pytest.raises(NetlinkError):
        vcan.up(FakeIPRoute(errno.EPERM), ["can0"])
