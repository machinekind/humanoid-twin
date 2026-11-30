"""The robot in MuJoCo, seen through its actuated joints, its IMU and its harness."""

from typing import TYPE_CHECKING, NamedTuple

import mujoco

from humanoid_twin.description.model import HARNESS

if TYPE_CHECKING:
    import numpy as np


class ImuReading(NamedTuple):
    orientation: np.ndarray  # quaternion w, x, y, z
    angular_velocity: np.ndarray  # rad/s
    specific_force: np.ndarray  # m/s²


class Body:
    def __init__(self, model: mujoco.MjModel):
        self._model = model
        self._data = mujoco.MjData(model)
        mujoco.mj_resetDataKeyframe(model, self._data, model.key("home").id)
        joints = model.actuator_trnid[:, 0]
        self._qpos = model.jnt_qposadr[joints]
        self._qvel = model.jnt_dofadr[joints]
        self._harness = model.equality(HARNESS).id

    @property
    def time(self) -> float:
        return self._data.time

    @property
    def actuated_joints(self) -> int:
        return self._model.nu

    def joints(self) -> tuple[np.ndarray, np.ndarray]:
        """Angles and velocities of the actuated joints, in actuator order."""
        return self._data.qpos[self._qpos], self._data.qvel[self._qvel]

    def pose(self) -> np.ndarray:
        """The positions of the base and all joints, as qpos of the model."""
        return self._data.qpos.copy()

    def imu(self) -> ImuReading:
        return ImuReading(
            *(
                self._data.sensor(name).data.copy()
                for name in ("orientation", "angular-velocity", "linear-acceleration")
            )
        )

    @property
    def harness(self) -> bool:
        """Whether the harness holds the robot."""
        return bool(self._data.eq_active[self._harness])

    @harness.setter
    def harness(self, on: bool) -> None:
        self._data.eq_active[self._harness] = on

    def step(self, joint_torque: np.ndarray) -> None:
        """Apply the torques to the actuated joints for one time step."""
        self._data.ctrl[:] = joint_torque
        mujoco.mj_step(self._model, self._data)
