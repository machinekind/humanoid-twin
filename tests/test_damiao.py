import pytest

from humanoid_twin import damiao
from humanoid_twin.motor import DM_J4340P, DM_J10010L, MitCommand, Motor, State

ENABLE = damiao.FIXED_PREFIX + bytes([damiao.ENABLE])
SET_ZERO = damiao.FIXED_PREFIX + bytes([damiao.SET_ZERO])


def test_zero_command_is_the_middle_of_each_range():
    # Each signed field maps to half of its integer range, truncated.
    assert damiao.encode_command(MitCommand(), DM_J4340P) == bytes([0x7F, 0xFF, 0x7F, 0xF0, 0x00, 0x00, 0x07, 0xFF])


@pytest.mark.parametrize("model", [DM_J4340P, DM_J10010L])
def test_command_round_trip(model):
    command = MitCommand(position=1.234, velocity=-3.5, kp=40.0, kd=2.0, torque=7.5)
    decoded = damiao.decode_command(damiao.encode_command(command, model), model)
    assert decoded.position == pytest.approx(command.position, abs=2 * model.position_max / 65535)
    for field, high in (("velocity", model.velocity_max), ("torque", model.torque_max)):
        assert getattr(decoded, field) == pytest.approx(getattr(command, field), abs=2 * high / 4095)
    assert decoded.kp == pytest.approx(command.kp, abs=model.kp_max / 4095)
    assert decoded.kd == pytest.approx(command.kd, abs=model.kd_max / 4095)


def test_command_fields_saturate():
    decoded = damiao.decode_command(damiao.encode_command(MitCommand(position=99.0, torque=-99.0), DM_J4340P), DM_J4340P)
    assert decoded.position == pytest.approx(DM_J4340P.position_max)
    assert decoded.torque == pytest.approx(-DM_J4340P.torque_max)


def test_status_carries_state_and_id():
    frame = damiao.encode_status(damiao.Status(13, State.ENABLED, 0.5, -1.0, 2.0), DM_J10010L)
    assert frame[0] == 0x1D
    status = damiao.decode_status(frame, DM_J10010L)
    assert status.state == State.ENABLED
    assert status.angle == pytest.approx(0.5, abs=1e-3)


def test_enable_then_command():
    responder = damiao.Responder(3, Motor(DM_J4340P))
    reply = responder.handle(3, ENABLE, 0.0, 0.0, 0.0)
    assert damiao.decode_status(reply, DM_J4340P).state == State.ENABLED
    responder.handle(3, damiao.encode_command(MitCommand(position=0.4, kp=40.0), DM_J4340P), 0.0, 0.0, 0.0)
    assert responder.motor.command.position == pytest.approx(0.4, abs=1e-3)


def test_set_zero_makes_the_angle_read_zero():
    responder = damiao.Responder(3, Motor(DM_J4340P))
    reply = responder.handle(3, SET_ZERO, 1.2, 0.0, 0.0)
    assert damiao.decode_status(reply, DM_J4340P).angle == pytest.approx(0.0, abs=1e-3)


def test_register_write_and_read():
    responder = damiao.Responder(0x105, Motor(DM_J4340P))
    write = bytes([0x05, 0x01, damiao.WRITE, 10, 1, 0, 0, 0])
    assert responder.handle(damiao.REGISTER_ID, write, 0.0, 0.0, 0.0) == write
    read = bytes([0x05, 0x01, damiao.READ, 10, 0xFF, 0xFF, 0xFF, 0xFF])
    assert responder.handle(damiao.REGISTER_ID, read, 0.0, 0.0, 0.0) == write[:2] + bytes([damiao.READ, 10, 1, 0, 0, 0])
    assert damiao.register_target(read) == 0x105


def test_refresh_returns_status_and_unknown_requests_get_no_reply():
    responder = damiao.Responder(3, Motor(DM_J4340P))
    refresh = bytes([3, 0, damiao.REFRESH, 0, 0, 0, 0, 0])
    assert damiao.decode_status(responder.handle(damiao.REGISTER_ID, refresh, 0.0, 0.0, 0.0), DM_J4340P).can_id == 3
    assert responder.handle(damiao.REGISTER_ID, bytes([3, 0, 0xAA, 1, 0, 0, 0, 0]), 0.0, 0.0, 0.0) is None
