"""The emulated motors answering on a bus, as the robot software sees them."""

import struct
import uuid

import can
import pytest

from humanoid_twin.description.robot_config import DM_J4340P, AnkleMotors, MotorConfig, RobotConfig
from humanoid_twin.devices.damiao.bus import MotorBus
from humanoid_twin.devices.damiao.motor import Motor, State

MASTER_ID_OFFSET = 0x10
CONFIG = RobotConfig(
    (MotorConfig(1, "can0", DM_J4340P, 1.0, 0.0, 0), MotorConfig(2, "can0", DM_J4340P, 1.0, 0.0, 1)),
    MASTER_ID_OFFSET,
    AnkleMotors(0, 0),
    AnkleMotors(0, 0),
)
ENABLE = b"\xff" * 7 + b"\xfc"
# Position +12.5 rad, kp 500, the other fields about zero.
MIT_COMMAND = bytes([0xFF, 0xFF, 0x80, 0x0F, 0xFF, 0x00, 0x08, 0x00])


@pytest.fixture
def setup():
    channel = uuid.uuid4().hex
    motors = [Motor(DM_J4340P), Motor(DM_J4340P)]
    twin_side = MotorBus({"can0": can.Bus(interface="virtual", channel=channel)}, CONFIG, motors)
    robot_side = can.Bus(interface="virtual", channel=channel)
    yield twin_side, robot_side, motors
    twin_side.close()
    robot_side.shutdown()


def exchange(twin_side, robot_side, frame_id: int, data: bytes, **options) -> can.Message | None:
    robot_side.send(can.Message(arbitration_id=frame_id, data=data, is_extended_id=False, **options))
    twin_side.update(0.0)
    return robot_side.recv(timeout=0.05)


def test_a_motor_answers_on_its_master_id_with_its_state(setup):
    twin_side, robot_side, motors = setup
    reply = exchange(twin_side, robot_side, 2, ENABLE)
    assert reply.arbitration_id == 2 + MASTER_ID_OFFSET
    assert reply.data[0] == State.ENABLED << 4 | 2
    assert [m.state for m in motors] == [State.DISABLED, State.ENABLED]


def test_a_mit_command_reaches_the_motor_and_is_counted(setup):
    twin_side, robot_side, motors = setup
    exchange(twin_side, robot_side, 1, MIT_COMMAND)
    assert motors[0].command.position == pytest.approx(DM_J4340P.position_max)
    assert motors[0].command.kp == pytest.approx(DM_J4340P.kp_max)
    assert twin_side.commands == 1


def test_a_register_keeps_the_value_written_to_it(setup):
    twin_side, robot_side, _ = setup
    value = struct.pack("<i", 1)
    exchange(twin_side, robot_side, 0x7FF, struct.pack("<HBB", 1, 0x55, 10) + value)
    reply = exchange(twin_side, robot_side, 0x7FF, struct.pack("<HBB", 1, 0x33, 10) + bytes(4))
    assert reply.arbitration_id == 1 + MASTER_ID_OFFSET
    assert reply.data[4:8] == value


@pytest.mark.parametrize(
    "frame_id, data, options",
    [(3, ENABLE, {}), (1, ENABLE[:7], {}), (1, ENABLE, {"is_remote_frame": True})],
    ids=["unknown motor", "short frame", "remote frame"],
)
def test_frames_that_address_no_motor_go_unanswered(setup, frame_id, data, options):
    twin_side, robot_side, _ = setup
    assert exchange(twin_side, robot_side, frame_id, data, **options) is None
