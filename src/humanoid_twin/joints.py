"""The motors of robot.yaml and their mapping to the joints of the model.

The robot software reads a joint angle as (motor angle + zero offset) · sign
and sends a target as target · sign − zero offset. Each ankle has a motor
pair, the long-rod motor first, which robot.yaml lists for the left leg and
then the right. The pair drives the ankle pitch and roll joints through the
linkage in ankle.py.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml

from humanoid_twin.ankle import Linkage
from humanoid_twin.motor import MODELS, MotorModel


@dataclass(frozen=True)
class MotorConfig:
    can_id: int
    bus: str
    model: MotorModel
    sign: float
    zero_offset: float
    joint: int
    kp: float
    kd: float


@dataclass(frozen=True)
class RobotConfig:
    motors: tuple[MotorConfig, ...]
    master_id_offset: int
    ankle_motors: tuple[int, int, int, int]


def load(path: Path) -> RobotConfig:
    with open(path) as f:
        cfg = yaml.safe_load(f)
    m, r = cfg["motors"], cfg["robot"]
    buses = [bus for bus, n in zip(m["motor_interface"], m["motor_num"]) for _ in range(n)]
    joint_of_motor = {motor: joint for joint, motor in enumerate(r["urdf2motor"])}
    motors = tuple(
        MotorConfig(
            can_id=m["motor_id"][i],
            bus=buses[i],
            model=MODELS[m["motor_model"][i]],
            sign=float(r["motor_sign"][i]),
            zero_offset=float(m["motor_zero_offset"][i]),
            joint=joint_of_motor[i],
            kp=float(r["kp"][i]),
            kd=float(r["kd"][i]),
        )
        for i in range(len(m["motor_id"]))
    )
    return RobotConfig(
        motors=motors,
        master_id_offset=m["master_id_offset"],
        ankle_motors=tuple(r["close_chain_motor_idx"]),
    )


class JointMap:
    """Converts joint state to motor state and motor torque to joint torque.

    joint_torque uses the linkage Jacobians at the joint angles of the last
    motor_state call.
    """

    def __init__(self, config: RobotConfig):
        self._joint = np.array([m.joint for m in config.motors])
        self._sign = np.array([m.sign for m in config.motors])
        self._offset = np.array([m.zero_offset for m in config.motors])
        a = config.ankle_motors
        self._pairs = (
            ([a[0], a[1]], self._joint[[a[0], a[1]]], Linkage(left=True)),
            ([a[2], a[3]], self._joint[[a[2], a[3]]], Linkage(left=False)),
        )
        self._direct = np.setdiff1d(np.arange(len(config.motors)), a)
        self._jacobians = [np.eye(2), np.eye(2)]

    def _angles(self, q: np.ndarray) -> np.ndarray:
        angle = np.zeros(len(self._joint))
        angle[self._direct] = q[self._joint[self._direct]]
        for motors, joints, linkage in self._pairs:
            angle[motors] = linkage.motor_angles(*q[joints])
        return angle

    def motor_state(self, q: np.ndarray, dq: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Motor angles and velocities, as the motors report them."""
        angle = self._angles(q)
        velocity = np.zeros(len(self._joint))
        velocity[self._direct] = dq[self._joint[self._direct]]
        for i, (motors, joints, linkage) in enumerate(self._pairs):
            self._jacobians[i] = linkage.jacobian(*q[joints])
            velocity[motors] = self._jacobians[i] @ dq[joints]
        return self._sign * angle - self._offset, self._sign * velocity

    def motor_targets(self, q: np.ndarray) -> np.ndarray:
        """Motor target angles that hold the joint angles q."""
        return self._sign * self._angles(q) - self._offset

    def joint_torque(self, motor_torque: np.ndarray) -> np.ndarray:
        """Joint torques that the motor torques produce."""
        logical = self._sign * motor_torque
        tau = np.zeros(len(self._joint))
        tau[self._joint[self._direct]] = logical[self._direct]
        for (motors, joints, _), jacobian in zip(self._pairs, self._jacobians):
            tau[joints] = jacobian.T @ logical[motors]
        return tau
