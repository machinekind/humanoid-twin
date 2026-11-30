"""Damiao CAN frames in MIT mode, answered from the motor's side.

A motor takes MIT commands and four fixed commands on its own CAN ID, and
register reads, register writes and status requests on 0x7FF. It answers
each of them on its master ID.
Field ranges come from the motor model. The integer fields are scaled
linearly over the range and truncated, as the roboparty_deploy driver does.
"""

import struct
from dataclasses import dataclass
from typing import TYPE_CHECKING

from humanoid_twin.devices.damiao.motor import MitCommand

if TYPE_CHECKING:
    from humanoid_twin.description.robot_config import MotorModel
    from humanoid_twin.devices.damiao.motor import Motor, State

REGISTER_ID = 0x7FF
FIXED_PREFIX = b"\xff" * 7
ENABLE, DISABLE, SET_ZERO, CLEAR_ERROR = 0xFC, 0xFD, 0xFE, 0xFB
READ, WRITE, REFRESH = 0x33, 0x55, 0xCC
TEMPERATURE = 30


def to_uint(value: float, low: float, high: float, bits: int) -> int:
    value = min(max(value, low), high)
    return int((value - low) * ((1 << bits) - 1) / (high - low))


def to_float(value: int, low: float, high: float, bits: int) -> float:
    return value * (high - low) / ((1 << bits) - 1) + low


def decode_command(d: bytes, m: MotorModel) -> MitCommand:
    return MitCommand(
        position=to_float(d[0] << 8 | d[1], -m.position_max, m.position_max, 16),
        velocity=to_float(d[2] << 4 | d[3] >> 4, -m.velocity_max, m.velocity_max, 12),
        kp=to_float((d[3] & 0xF) << 8 | d[4], 0.0, m.kp_max, 12),
        kd=to_float(d[5] << 4 | d[6] >> 4, 0.0, m.kd_max, 12),
        torque=to_float((d[6] & 0xF) << 8 | d[7], -m.torque_max, m.torque_max, 12),
    )


@dataclass(frozen=True)
class Status:
    can_id: int
    state: State
    angle: float
    velocity: float
    torque: float


def encode_status(s: Status, m: MotorModel) -> bytes:
    p = to_uint(s.angle, -m.position_max, m.position_max, 16)
    v = to_uint(s.velocity, -m.velocity_max, m.velocity_max, 12)
    t = to_uint(s.torque, -m.torque_max, m.torque_max, 12)
    return bytes(
        [
            s.state << 4 | s.can_id & 0xF,
            p >> 8,
            p & 0xFF,
            v >> 4,
            (v & 0xF) << 4 | t >> 8,
            t & 0xFF,
            TEMPERATURE,
            TEMPERATURE,
        ]
    )


def register_target(data: bytes) -> int:
    """CAN ID of the motor that a register request on 0x7FF addresses."""
    return struct.unpack_from("<H", data)[0]


class Responder:
    """Answers the frames addressed to one motor and keeps its registers."""

    def __init__(self, can_id: int, motor: Motor):
        self.can_id = can_id
        self.motor = motor
        self.registers: dict[int, bytes] = {}
        self._commands = 0

    @property
    def commands(self) -> int:
        """MIT commands received so far."""
        return self._commands

    def handle(self, frame_id: int, data: bytes) -> bytes | None:
        """Act on a frame and return the reply, or None for a request it does not know."""
        if frame_id == REGISTER_ID:
            return self._register_request(data)
        fixed = self._fixed_command(data)
        if fixed is not None:
            fixed()
        else:
            self.motor.follow(decode_command(data, self.motor.model))
            self._commands += 1
        return self._status()

    def _fixed_command(self, data: bytes):
        if data[:7] != FIXED_PREFIX:
            return None
        m = self.motor
        # The emulated motor has no errors, so clearing them only answers.
        return {ENABLE: m.enable, DISABLE: m.disable, SET_ZERO: m.set_zero, CLEAR_ERROR: lambda: None}.get(data[7])

    def _register_request(self, data: bytes) -> bytes | None:
        command, register = data[2], data[3]
        if command == WRITE:
            self.registers[register] = bytes(data[4:8])
        if command in (READ, WRITE):
            return bytes(data[0:4]) + self.registers.get(register, bytes(4))
        return self._status() if command == REFRESH else None

    def _status(self) -> bytes:
        m = self.motor
        return encode_status(Status(self.can_id, m.state, m.angle, m.velocity, m.torque), m.model)
