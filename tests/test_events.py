from types import SimpleNamespace

import pytest

from humanoid_twin.devices.damiao.motor import State
from humanoid_twin.events import PERIOD, HardwareEvents


@pytest.fixture
def hardware():
    hardware = SimpleNamespace(
        body=SimpleNamespace(harness=True),
        motors=[SimpleNamespace(state=State.DISABLED) for _ in range(3)],
        bus=SimpleNamespace(commands=0),
        computer_on=False,
        lines=[],
    )
    hardware.events = HardwareEvents(
        hardware.lines.append, hardware.body, hardware.motors, hardware.bus, lambda: hardware.computer_on
    )
    return hardware


def reported(hardware, periods: range) -> list[str]:
    hardware.lines.clear()
    for n in periods:
        hardware.events.update(n * PERIOD)
    return [line.split(" s  ", 1)[1] for line in hardware.lines]


def test_the_state_is_reported_once_it_has_lasted_a_period(hardware):
    assert reported(hardware, range(1)) == []
    assert reported(hardware, range(1, 5)) == [
        "robot computer off",
        "motors: 3 disabled",
        "no MIT commands",
        "harness on",
    ]


def test_a_change_is_reported_once(hardware):
    reported(hardware, range(2))
    hardware.computer_on = True
    hardware.motors[0].state = State.ENABLED
    assert reported(hardware, range(2, 6)) == ["robot computer on", "motors: 2 disabled, 1 enabled"]


def test_a_change_shorter_than_a_period_is_not_reported(hardware):
    reported(hardware, range(2))
    hardware.body.harness = False
    reported(hardware, range(2, 3))
    hardware.body.harness = True
    assert reported(hardware, range(3, 6)) == []


def test_commands_that_keep_coming_are_reported(hardware):
    reported(hardware, range(2))
    lines = []
    for n in range(2, 5):
        hardware.bus.commands += 50
        lines += reported(hardware, range(n, n + 1))
    assert lines == ["receiving MIT commands"]
