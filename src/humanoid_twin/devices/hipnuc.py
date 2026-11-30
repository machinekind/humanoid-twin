"""The HiPNUC IMU, which sends 0x91 packets through a serial port.

A frame is the sync bytes 5A A5, the payload length, a CRC-16/XMODEM over the
first four bytes and the payload, and the payload. All fields are
little-endian.
"""

import binascii
import struct
from typing import TYPE_CHECKING, Protocol

import numpy as np

from humanoid_twin.simulation.loop import Periodic

if TYPE_CHECKING:
    from humanoid_twin.simulation.body import Body, ImuReading

RATE = 500.0
GRAVITY = 9.8  # the driver converts the acceleration from g with this value
# Tag, reserved, temperature °C, pressure Pa, time ms, acceleration g,
# angular velocity °/s, magnetic field µT, roll, pitch and yaw °, quaternion.
HI91 = struct.Struct("<BHbfI3f3f3f3f4f")
# Values the robot software does not use.
TEMPERATURE = 30
PRESSURE = 101325.0
NO_MAGNETIC_FIELD = (0.0, 0.0, 0.0)


def frame(payload: bytes) -> bytes:
    header = bytes([0x5A, 0xA5]) + struct.pack("<H", len(payload))
    return header + struct.pack("<H", binascii.crc_hqx(header + payload, 0)) + payload


def euler(quat: np.ndarray) -> tuple[float, float, float]:
    """Roll, pitch and yaw in degrees, from a w, x, y, z quaternion."""
    w, x, y, z = quat
    roll = np.arctan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = np.arcsin(np.clip(2 * (w * y - z * x), -1.0, 1.0))
    yaw = np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return tuple(np.degrees([roll, pitch, yaw]))


def hi91(reading: ImuReading, time: float) -> bytes:
    """The 0x91 payload for a reading at a time in seconds."""
    return HI91.pack(
        0x91,
        0,
        TEMPERATURE,
        PRESSURE,
        int(time * 1000) & 0xFFFFFFFF,
        *(reading.specific_force / GRAVITY),
        *np.degrees(reading.angular_velocity),
        *NO_MAGNETIC_FIELD,
        *euler(reading.orientation),
        *reading.orientation,
    )


class Port(Protocol):
    def write(self, data: bytes) -> None: ...


class Imu:
    """The device that sends the IMU readings of the body through a port at
    the rate of the IMU."""

    def __init__(self, port: Port, body: Body):
        self._port = port
        self._body = body
        self._periodic = Periodic(1 / RATE)

    def update(self, time: float) -> None:
        if self._periodic.due(time):
            self._port.write(frame(hi91(self._body.imu(), time)))
