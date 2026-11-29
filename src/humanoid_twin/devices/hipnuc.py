"""The HiPNUC IMU, which sends 0x91 packets through a serial port.

A frame is the sync bytes 5A A5, the payload length, a CRC-16/XMODEM over the
first four bytes and the payload, and the payload. All fields are
little-endian.
"""

import binascii
import os
import struct
import tty
from pathlib import Path

import numpy as np

from humanoid_twin.simulation.body import Body, ImuReading
from humanoid_twin.simulation.loop import Periodic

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
        0x91, 0, TEMPERATURE, PRESSURE, int(time * 1000) & 0xFFFFFFFF,
        *(reading.specific_force / GRAVITY), *np.degrees(reading.angular_velocity), *NO_MAGNETIC_FIELD,
        *euler(reading.orientation), *reading.orientation,
    )


class ImuPort:
    """A pseudo-terminal that the robot software opens as the serial port of the IMU.

    path becomes a symlink to the terminal. The port sends the IMU readings
    of the body at the rate of the IMU.
    """

    def __init__(self, path: Path, body: Body):
        self._body = body
        self._periodic = Periodic(1 / RATE)
        self._master, self._slave = os.openpty()
        tty.setraw(self._slave)
        os.set_blocking(self._master, False)
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.unlink(missing_ok=True)
        self.path.symlink_to(os.ttyname(self._slave))

    def update(self, time: float) -> None:
        if self._periodic.due(time):
            self.send(self._body.imu(), time)

    def send(self, reading: ImuReading, time: float) -> None:
        try:
            os.write(self._master, frame(hi91(reading, time)))
        except BlockingIOError:
            pass  # Nobody reads the port, and its buffer is full.

    def close(self) -> None:
        self.path.unlink(missing_ok=True)
        os.close(self._master)
        os.close(self._slave)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
