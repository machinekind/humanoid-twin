"""The simulated robot: the model driven by emulated Damiao motors."""

import time

import mujoco
import mujoco.viewer
import numpy as np

from humanoid_twin.joints import JointMap, RobotConfig
from humanoid_twin.motor import Motor

VIEWER_PERIOD = 1 / 60
# The simulation clock restarts from the wall clock when it falls further
# behind, for example after a reset in the viewer or a slow step.
MAX_LAG = 0.1


class Twin:
    def __init__(self, model: mujoco.MjModel, config: RobotConfig):
        if model.nu != len(config.motors):
            raise ValueError(f"model has {model.nu} actuators, robot.yaml {len(config.motors)} motors")
        self.model = model
        self.data = mujoco.MjData(model)
        self.config = config
        self.map = JointMap(config)
        self.motors = [Motor(m.model) for m in config.motors]
        joints = model.actuator_trnid[:, 0]
        self._qpos = model.jnt_qposadr[joints]
        self._qvel = model.jnt_dofadr[joints]
        n = len(self.motors)
        self.rotor_angle = np.zeros(n)
        self.motor_velocity = np.zeros(n)
        self.motor_torque = np.zeros(n)

    def joint_state(self) -> tuple[np.ndarray, np.ndarray]:
        return self.data.qpos[self._qpos], self.data.qvel[self._qvel]

    def step(self) -> None:
        """Apply the motor torques for the current state and advance one time step."""
        self.rotor_angle, self.motor_velocity = self.map.motor_state(*self.joint_state())
        self.motor_torque = np.array(
            [m.torque(a, v) for m, a, v in zip(self.motors, self.rotor_angle, self.motor_velocity)]
        )
        self.data.ctrl[:] = self.map.joint_torque(self.motor_torque)
        mujoco.mj_step(self.model, self.data)

    def run(self, link=None) -> None:
        """Run in real time in the viewer until the window closes.

        link, a CanLink, answers the motor frames before every time step.
        """
        with mujoco.viewer.launch_passive(self.model, self.data) as viewer:
            start = time.perf_counter() - self.data.time
            next_sync = 0.0
            while viewer.is_running():
                now = time.perf_counter() - start
                if now - self.data.time > MAX_LAG:
                    start = time.perf_counter() - self.data.time
                    now = self.data.time
                with viewer.lock():
                    while self.data.time < now:
                        if link is not None:
                            link.service(self.rotor_angle, self.motor_velocity, self.motor_torque)
                        self.step()
                if now >= next_sync:
                    viewer.sync()
                    next_sync = now + VIEWER_PERIOD
                time.sleep(max(0.0, self.data.time - (time.perf_counter() - start)))
