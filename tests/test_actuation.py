"""The motors of robot.yaml as the robot software sees them."""

import numpy as np
import pytest

from humanoid_twin import paths
from humanoid_twin.description import robot_config
from humanoid_twin.description.ankle import Linkage
from humanoid_twin.simulation.actuation import Actuation

CONFIG = robot_config.load(paths.ROBOT_YAML)
MOTORS = len(CONFIG.motors)
SIGN = np.array([m.sign for m in CONFIG.motors])
OFFSET = np.array([m.zero_offset for m in CONFIG.motors])
JOINT = np.array([m.joint for m in CONFIG.motors])
ANKLES = [(CONFIG.left_ankle, True), (CONFIG.right_ankle, False)]
ANKLE_MOTORS = [i for ankle, _ in ANKLES for i in (ankle.long_rod, ankle.short_rod)]
DIRECT = [i for i in range(MOTORS) if i not in ANKLE_MOTORS]


def random_state(seed: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    return rng.uniform(-0.3, 0.3, MOTORS), rng.uniform(-2.0, 2.0, MOTORS)


def as_robot_software_reads(angle: np.ndarray) -> np.ndarray:
    return (angle + OFFSET) * SIGN


@pytest.mark.parametrize("seed", range(5))
def test_the_robot_software_reads_the_joint_angles_of_directly_driven_joints(seed):
    q, dq = random_state(seed)
    reading = Actuation(CONFIG).read(q, dq)
    np.testing.assert_allclose(as_robot_software_reads(reading.angle)[DIRECT], q[JOINT[DIRECT]])
    np.testing.assert_allclose((reading.velocity * SIGN)[DIRECT], dq[JOINT[DIRECT]])


@pytest.mark.parametrize("seed", range(5))
def test_the_robot_software_reads_the_linkage_angles_of_the_ankle_motors(seed):
    q, dq = random_state(seed)
    reading = Actuation(CONFIG).read(q, dq)
    read = as_robot_software_reads(reading.angle)
    for ankle, left in ANKLES:
        motors = [ankle.long_rod, ankle.short_rod]
        pitch, roll = q[JOINT[motors]]
        np.testing.assert_allclose(read[motors], Linkage(left).motor_angles(pitch, roll))


@pytest.mark.parametrize("seed", range(5))
def test_the_joints_take_the_power_the_motors_give(seed):
    q, dq = random_state(seed)
    motor_torque = np.random.default_rng(seed + 100).uniform(-10.0, 10.0, MOTORS)
    actuation = Actuation(CONFIG)
    reading = actuation.read(q, dq)
    joint_torque = actuation.joint_torque(motor_torque, reading)
    assert joint_torque @ dq == pytest.approx(motor_torque @ reading.velocity, rel=1e-6)
