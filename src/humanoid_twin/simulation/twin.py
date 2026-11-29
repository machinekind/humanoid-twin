"""The simulated robot: the model driven by emulated Damiao motors."""

import time

import mujoco
import numpy as np

from humanoid_twin import events as events_module
from humanoid_twin.description.robot_config import JointMap, RobotConfig
from humanoid_twin.devices import hipnuc as imu_module
from humanoid_twin.devices.damiao.motor import Motor

# The simulation clock restarts from the wall clock when it falls further
# behind, for example after a slow step.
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
        # Set from a signal handler to end run().
        self.stopping = False
        n = len(self.motors)
        self.rotor_angle = np.zeros(n)
        self.motor_velocity = np.zeros(n)
        self.motor_torque = np.zeros(n)

    def joint_state(self) -> tuple[np.ndarray, np.ndarray]:
        return self.data.qpos[self._qpos], self.data.qvel[self._qvel]

    def imu_state(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Orientation, angular velocity and specific force at the IMU site."""
        return tuple(
            self.data.sensor(name).data.copy() for name in ("orientation", "angular-velocity", "linear-acceleration")
        )

    def step(self) -> None:
        """Apply the motor torques for the current state and advance one time step."""
        self.rotor_angle, self.motor_velocity = self.map.motor_state(*self.joint_state())
        self.motor_torque = np.array(
            [m.torque(a, v) for m, a, v in zip(self.motors, self.rotor_angle, self.motor_velocity)]
        )
        self.data.ctrl[:] = self.map.joint_torque(self.motor_torque)
        mujoco.mj_step(self.model, self.data)

    def run(self, link=None, imu=None, state=None, events=None) -> None:
        """Run in real time until Ctrl+C or until stopping is set.

        link, a CanLink, answers the motor frames before every time step. imu,
        an Imu, sends the IMU readings at the rate of the IMU. state, a
        SharedState, receives the joint positions for viewers and gives the
        equality constraints they switch. events, an Events, reports changes
        in the hardware.
        """
        start = time.perf_counter() - self.data.time
        imu_tick = -1
        events_tick = -1
        try:
            while not self.stopping:
                now = time.perf_counter() - start
                if now - self.data.time > MAX_LAG:
                    start = time.perf_counter() - self.data.time
                    now = self.data.time
                if state is not None:
                    self.data.eq_active[:] = state.eq_active
                while self.data.time < now:
                    if link is not None:
                        link.service(self.rotor_angle, self.motor_velocity, self.motor_torque)
                    self.step()
                    tick = int(self.data.time * imu_module.RATE + 1e-9)
                    if imu is not None and tick != imu_tick:
                        imu.send(*self.imu_state(), self.data.time)
                        imu_tick = tick
                    tick = int(self.data.time / events_module.PERIOD + 1e-9)
                    if events is not None and tick != events_tick:
                        events.check()
                        events_tick = tick
                if state is not None:
                    state.qpos[:] = self.data.qpos
                    state.time[0] = self.data.time
                time.sleep(max(0.0, self.data.time - (time.perf_counter() - start)))
        except KeyboardInterrupt:
            pass
