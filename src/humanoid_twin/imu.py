"""The HiPNUC IMU, sending 0x91 packets through a pseudo-terminal.

A frame is the sync bytes 5A A5, the payload length, a CRC-16 over the first
four bytes and the payload, and the payload. All fields are little-endian.
"""

import os
import struct
import tty
from pathlib import Path

import numpy as np

RATE = 500.0
GRAVITY = 9.8  # the driver converts the acceleration from g with this value
HI91 = struct.Struct("<BHbfI3f3f3f3f4f")


def crc16(data: bytes, crc: int = 0) -> int:
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = (crc << 1 ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return crc


def frame(payload: bytes) -> bytes:
    header = bytes([0x5A, 0xA5]) + struct.pack("<H", len(payload))
    return header + struct.pack("<H", crc16(header + payload)) + payload


def euler(quat: np.ndarray) -> tuple[float, float, float]:
    """Roll, pitch and yaw in degrees, from a w, x, y, z quaternion."""
    w, x, y, z = quat
    roll = np.arctan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = np.arcsin(np.clip(2 * (w * y - z * x), -1.0, 1.0))
    yaw = np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return tuple(np.degrees([roll, pitch, yaw]))


def hi91(quat: np.ndarray, gyro: np.ndarray, acc: np.ndarray, time: float) -> bytes:
    """The 0x91 payload for an orientation, an angular velocity in rad/s and
    a specific force in m/s²."""
    return HI91.pack(
        0x91, 0, 30, 101325.0, int(time * 1000) & 0xFFFFFFFF,
        *(acc / GRAVITY), *np.degrees(gyro), 0.0, 0.0, 0.0,
        *euler(quat), *quat,
    )


class Imu:
    """A pseudo-terminal that the robot software opens as the IMU serial port.

    path becomes a symlink to the terminal.
    """

    def __init__(self, path: Path):
        self.master, self._slave = os.openpty()
        tty.setraw(self._slave)
        os.set_blocking(self.master, False)
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.unlink(missing_ok=True)
        self.path.symlink_to(os.ttyname(self._slave))

    def send(self, quat: np.ndarray, gyro: np.ndarray, acc: np.ndarray, time: float) -> None:
        try:
            os.write(self.master, frame(hi91(quat, gyro, acc, time)))
        except BlockingIOError:
            pass  # Nobody reads the port, and its buffer is full.

    def close(self) -> None:
        self.path.unlink(missing_ok=True)
        os.close(self.master)
        os.close(self._slave)
