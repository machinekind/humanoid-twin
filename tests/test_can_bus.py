"""Frames over a real SocketCAN interface. Needs a vcan interface, which
`pixi run test-can` creates in a network namespace of its own."""

import subprocess

import numpy as np
import pytest

from humanoid_twin import damiao
from humanoid_twin.can_bus import Bus, CanLink
from humanoid_twin.joints import MotorConfig, RobotConfig
from humanoid_twin.motor import DM_J4340P, MitCommand, Motor, State


def motor_config(can_id: int) -> MotorConfig:
    return MotorConfig(can_id, "can0", DM_J4340P, 1.0, 0.0, can_id - 1, 40.0, 2.0)


def test_link_answers_on_the_master_id(vcan):
    config = RobotConfig((motor_config(1), motor_config(2)), 16, (0, 0, 0, 0))
    motors = [Motor(DM_J4340P), Motor(DM_J4340P)]
    link = CanLink(config, motors, {"can0": vcan})
    host = Bus(vcan)
    host.send(2, damiao.FIXED_PREFIX + bytes([damiao.ENABLE]))
    host.send(2, damiao.encode_command(MitCommand(position=0.3, kp=40.0), DM_J4340P))
    link.service(np.array([0.0, 0.1]), np.zeros(2), np.zeros(2))
    replies = host.receive()
    assert [frame_id for frame_id, _ in replies] == [18, 18]
    status = damiao.decode_status(replies[-1][1], DM_J4340P)
    assert status.state == State.ENABLED
    assert status.angle == pytest.approx(0.1, abs=1e-3)
    assert motors[1].command.position == pytest.approx(0.3, abs=1e-3)
    assert motors[0].state == State.DISABLED
    link.close()
    host.close()
