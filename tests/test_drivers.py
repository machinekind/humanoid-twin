"""The roboparty_deploy motor and IMU drivers against the emulated devices.

`pixi run test` builds the drivers and provides the vcan interface. The
drivers run in a process of their own, because their calls hold the Python GIL
while they wait for the device.
"""

import json
import struct
import subprocess
import sys
import threading
import time

import numpy as np
import pytest

from humanoid_twin.description.robot_config import DM_J4340P, AnkleMotors, MotorConfig, RobotConfig
from humanoid_twin.devices import hipnuc
from humanoid_twin.devices.damiao.bus import MotorBus
from humanoid_twin.devices.damiao.motor import Motor, State
from humanoid_twin.devices.pty import PseudoTerminal
from humanoid_twin.simulation.body import ImuReading

ROTOR_ANGLE = 0.25

DRIVER = """
import json, sys, time
import motors_py

driver = motors_py.MotorDriver.create_motor(
    motor_id=1, interface_type="can", interface=sys.argv[1], motor_type="DM", motor_model=0, master_id_offset=16
)
result = {"init": driver.init_motor()}
time.sleep(0.05)
driver.motor_mit_cmd(0.4, 0.0, 40.0, 2.0, 0.0)
time.sleep(0.05)
result["angle"] = driver.get_motor_pos()
result["zero_set"] = driver.set_motor_zero()
result["angle_after_zero"] = driver.get_motor_pos()
driver.deinit_motor()
time.sleep(0.05)
print(json.dumps(result))
"""


def test_motor_driver_controls_the_emulated_motor(vcan):
    pytest.importorskip("motors_py")
    config = RobotConfig((MotorConfig(1, "can0", DM_J4340P, 1.0, 0.0, 0),), 16, AnkleMotors(0, 0), AnkleMotors(0, 0))
    motor = Motor(DM_J4340P)
    bus = MotorBus.open(config, [motor], {"can0": vcan})
    responder = bus.responder("can0", 1)
    states = []
    stop = threading.Event()

    def serve():
        while not stop.is_set():
            motor.drive(ROTOR_ANGLE, 0.0)
            bus.update(0.0)
            if not states or states[-1] != motor.state:
                states.append(motor.state)
            time.sleep(0.001)

    thread = threading.Thread(target=serve)
    thread.start()
    try:
        out = subprocess.run([sys.executable, "-c", DRIVER, vcan], capture_output=True, text=True, check=True)
    finally:
        stop.set()
        thread.join()
        bus.close()
    result = json.loads(out.stdout.splitlines()[-1])

    # The driver keeps only error states from the replies, so 0 means no error.
    assert result["init"] == 0
    assert states == [State.DISABLED, State.ENABLED, State.DISABLED]
    assert responder.registers[10] == struct.pack("<i", 1)  # control mode MIT
    assert motor.command.position == pytest.approx(0.4, abs=1e-3)
    assert motor.command.kp == pytest.approx(40.0, abs=0.2)
    assert result["angle"] == pytest.approx(ROTOR_ANGLE, abs=1e-3)
    assert result["zero_set"]
    assert motor.zero == pytest.approx(ROTOR_ANGLE)
    assert result["angle_after_zero"] == pytest.approx(0.0, abs=1e-3)


IMU_DRIVER = """
import json, sys, time
import imu_py

driver = imu_py.IMUDriver.create_imu(
    imu_id=8, interface_type="serial", interface=sys.argv[1], imu_type="HIPNUC", baudrate=921600
)
time.sleep(0.3)
print(json.dumps({"quat": driver.get_quat(), "gyro": driver.get_ang_vel(), "acc": driver.get_lin_acc()}))
"""


def test_imu_driver_reads_the_emulated_imu(tmp_path):
    pytest.importorskip("imu_py")
    quat = np.array([0.9659258, 0.0, 0.258819, 0.0])
    gyro = np.array([0.1, -0.2, 0.3])
    acc = np.array([0.5, 0.0, 9.8])
    port = PseudoTerminal(tmp_path / "ttyIMU")
    stop = threading.Event()

    def stream():
        while not stop.is_set():
            port.write(hipnuc.frame(hipnuc.hi91(ImuReading(quat, gyro, acc), time.monotonic())))
            time.sleep(1 / hipnuc.RATE)

    thread = threading.Thread(target=stream)
    thread.start()
    try:
        out = subprocess.run(
            [sys.executable, "-c", IMU_DRIVER, str(port.path)], capture_output=True, text=True, check=True
        )
    finally:
        stop.set()
        thread.join()
        port.close()
    result = json.loads(out.stdout.splitlines()[-1])

    np.testing.assert_allclose(result["quat"], quat, atol=1e-6)
    np.testing.assert_allclose(result["gyro"], gyro, atol=1e-6)
    np.testing.assert_allclose(result["acc"], acc, atol=1e-5)
