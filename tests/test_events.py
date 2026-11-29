from types import SimpleNamespace

import numpy as np

from humanoid_twin.damiao import Responder
from humanoid_twin.events import Events
from humanoid_twin.motor import DM_J4340P, Motor, State


def setup():
    motors = [Motor(DM_J4340P) for _ in range(3)]
    twin = SimpleNamespace(motors=motors, data=SimpleNamespace(time=0.0, eq_active=np.array([1])))
    link = SimpleNamespace(responders={("can0", i): (i, Responder(i, m)) for i, m in enumerate(motors)})
    lines = []
    return twin, link, Events(twin, link, lines.append, lambda: False), lines


def test_a_state_is_reported_once_after_it_lasts_a_period():
    twin, link, events, lines = setup()
    events.check()
    assert lines == []
    events.check()
    events.check()
    assert [line.split(" s  ", 1)[1] for line in lines] == [
        "robot computer off", "motors: 3 disabled", "no MIT commands", "harness on"
    ]


def test_a_passing_state_is_not_reported():
    twin, link, events, lines = setup()
    events.check()
    events.check()
    lines.clear()
    twin.motors[0].state = State.ENABLED
    events.check()
    for motor in twin.motors:
        motor.state = State.ENABLED
    events.check()
    events.check()
    assert [line.split(" s  ", 1)[1] for line in lines] == ["motors: 3 enabled"]


def test_commands_start_and_stop():
    twin, link, events, lines = setup()
    events.check()
    events.check()
    lines.clear()
    for _ in range(2):
        link.responders[("can0", 0)][1].commands += 1
        events.check()
    events.check()
    events.check()
    assert [line.split(" s  ", 1)[1] for line in lines] == ["receiving MIT commands", "no MIT commands"]
