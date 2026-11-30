"""How the motors of robot.yaml move the actuated joints of the model.

The robot software reads a joint angle as (motor angle + zero offset) · sign
and sends a target as target · sign − zero offset. Every other motor turns its
joint directly. The two motors of an ankle drive its pitch and roll joints
through the rods of the linkage.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from humanoid_twin.description.ankle import Linkage

if TYPE_CHECKING:
    from humanoid_twin.description.robot_config import AnkleMotors, RobotConfig


@dataclass(frozen=True)
class Ankle:
    motors: np.ndarray  # long-rod motor, short-rod motor
    joints: np.ndarray  # pitch joint, roll joint
    linkage: Linkage


@dataclass(frozen=True)
class MotorReading:
    """The motor angles and velocities for one joint state, with the ankle
    Jacobians that turn motor torques back into joint torques there."""

    angle: np.ndarray
    velocity: np.ndarray
    ankle_jacobians: tuple[np.ndarray, ...]


class Actuation:
    def __init__(self, config: RobotConfig):
        self._joint = np.array([m.joint for m in config.motors])
        self._sign = np.array([m.sign for m in config.motors])
        self._offset = np.array([m.zero_offset for m in config.motors])
        self._ankles = (self._ankle(config.left_ankle, left=True), self._ankle(config.right_ankle, left=False))
        ankle_motors = np.concatenate([ankle.motors for ankle in self._ankles])
        self._direct = np.setdiff1d(np.arange(len(config.motors)), ankle_motors)

    def _ankle(self, motors: AnkleMotors, left: bool) -> Ankle:
        indices = np.array([motors.long_rod, motors.short_rod])
        return Ankle(indices, self._joint[indices], Linkage(left))

    def read(self, q: np.ndarray, dq: np.ndarray) -> MotorReading:
        """The angles and velocities the motors report at joint angles q and velocities dq."""
        angle = np.zeros(len(self._joint))
        velocity = np.zeros(len(self._joint))
        angle[self._direct] = q[self._joint[self._direct]]
        velocity[self._direct] = dq[self._joint[self._direct]]
        jacobians = []
        for ankle in self._ankles:
            jacobian = ankle.linkage.jacobian(*q[ankle.joints])
            angle[ankle.motors] = ankle.linkage.motor_angles(*q[ankle.joints])
            velocity[ankle.motors] = jacobian @ dq[ankle.joints]
            jacobians.append(jacobian)
        return MotorReading(self._sign * angle - self._offset, self._sign * velocity, tuple(jacobians))

    def joint_torque(self, motor_torque: np.ndarray, reading: MotorReading) -> np.ndarray:
        """The joint torques that the motor torques produce at the joint state of reading."""
        torque = self._sign * motor_torque
        joint_torque = np.zeros(len(self._joint))
        joint_torque[self._joint[self._direct]] = torque[self._direct]
        for ankle, jacobian in zip(self._ankles, reading.ankle_jacobians, strict=True):
            joint_torque[ankle.joints] = jacobian.T @ torque[ankle.motors]
        return joint_torque
