import os
import struct

import numpy as np
import pytest

from humanoid_twin import imu

QUAT = np.array([0.9659258, 0.0, 0.258819, 0.0])  # 30° pitch
GYRO = np.array([0.1, -0.2, 0.3])
ACC = np.array([0.5, 0.0, 9.8])


def test_crc_is_crc16_xmodem():
    assert imu.crc16(b"123456789") == 0x31C3


def test_frame_layout():
    data = imu.frame(imu.hi91(QUAT, GYRO, ACC, 1.5))
    assert data[:2] == bytes([0x5A, 0xA5])
    length, crc = struct.unpack_from("<HH", data, 2)
    assert length == 76 == len(data) - 6
    assert crc == imu.crc16(data[:4] + data[6:])


def test_payload_units():
    fields = imu.HI91.unpack(imu.hi91(QUAT, GYRO, ACC, 1.5))
    assert fields[0] == 0x91
    assert fields[4] == 1500
    np.testing.assert_allclose(fields[5:8], ACC / imu.GRAVITY, rtol=1e-6)
    np.testing.assert_allclose(fields[8:11], np.degrees(GYRO), rtol=1e-6)
    assert fields[15] == pytest.approx(30.0, abs=1e-3)  # pitch
    np.testing.assert_allclose(fields[17:21], QUAT, rtol=1e-6)


def test_frames_reach_the_terminal(tmp_path):
    port = imu.Imu(tmp_path / "ttyIMU")
    reader = os.open(port.path, os.O_RDONLY | os.O_NOCTTY)
    port.send(QUAT, GYRO, ACC, 0.0)
    expected = imu.frame(imu.hi91(QUAT, GYRO, ACC, 0.0))
    assert os.read(reader, 1024) == expected
    os.close(reader)
    port.close()
    assert not port.path.exists()
