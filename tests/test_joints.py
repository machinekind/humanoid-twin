import numpy as np
import pytest
import yaml

from humanoid_twin import joints
from humanoid_twin.motor import DM_J4340P, DM_J10010L

# Six motors on two buses: one direct joint and the ankle pair of each leg.
ROBOT_YAML = {
    "motors": {
        "motor_id": [1, 2, 3, 4, 5, 6],
        "motor_interface": ["can0", "can1"],
        "motor_num": [3, 3],
        "motor_model": [1, 0, 0, 1, 0, 0],
        "master_id_offset": 16,
        "motor_zero_offset": [0.0, 0.0, 0.0, 2.0, 0.0, 0.0],
    },
    "robot": {
        "kp": [100.0, 40.0, 40.0, 100.0, 40.0, 40.0],
        "kd": [3.3, 2.0, 2.0, 3.3, 2.0, 2.0],
        "motor_sign": [1, 1, 1, -1, -1, -1],
        "close_chain_motor_idx": [1, 2, 4, 5],
        "urdf2motor": [0, 1, 2, 3, 4, 5],
    },
}


@pytest.fixture
def config(tmp_path):
    path = tmp_path / "robot.yaml"
    path.write_text(yaml.safe_dump(ROBOT_YAML))
    return joints.load(path)


def test_load(config):
    assert [m.bus for m in config.motors] == ["can0"] * 3 + ["can1"] * 3
    assert config.motors[0].model == DM_J10010L
    assert config.motors[1].model == DM_J4340P
    assert config.ankle_motors == (1, 2, 4, 5)
    assert config.master_id_offset == 16


def test_sign_and_zero_offset(config):
    q = np.array([0.0, 0.0, 0.0, 0.5, 0.0, 0.0])
    angle, velocity = joints.JointMap(config).motor_state(q, np.array([0, 0, 0, 0.3, 0, 0]))
    assert angle[3] == pytest.approx(-0.5 - 2.0)
    assert velocity[3] == pytest.approx(-0.3)


def test_targets_match_state(config):
    q = np.array([0.1, -0.2, 0.1, -0.3, -0.2, -0.1])
    joint_map = joints.JointMap(config)
    np.testing.assert_allclose(joint_map.motor_targets(q), joint_map.motor_state(q, np.zeros(6))[0])


def test_motor_and_joint_power_agree(config):
    rng = np.random.default_rng(0)
    joint_map = joints.JointMap(config)
    for _ in range(20):
        q = rng.uniform(-0.3, 0.3, 6)
        dq = rng.uniform(-2.0, 2.0, 6)
        motor_torque = rng.uniform(-20.0, 20.0, 6)
        _, motor_velocity = joint_map.motor_state(q, dq)
        joint_torque = joint_map.joint_torque(motor_torque)
        assert joint_torque @ dq == pytest.approx(motor_torque @ motor_velocity)
