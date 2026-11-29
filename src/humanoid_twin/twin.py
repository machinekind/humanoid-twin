"""The simulated robot: the model driven by emulated Damiao motors."""

import contextlib
import time

import mujoco
import mujoco.viewer
import numpy as np

from humanoid_twin import imu as imu_module
from humanoid_twin.joints import JointMap, RobotConfig
from humanoid_twin.motor import MitCommand, Motor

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
        return tuple(self.data.sensor(name).data.copy() for name in ("imu_quat", "imu_gyro", "imu_acc"))

    def hold(self, q: np.ndarray) -> None:
        """Enable every motor and command it to hold the joint angles q with
        the gains of robot.yaml, as the robot software does after its reset."""
        for motor, config, target in zip(self.motors, self.config.motors, self.map.motor_targets(q)):
            motor.command = MitCommand(position=target, kp=config.kp, kd=config.kd)
            motor.enable()

    def step(self) -> None:
        """Apply the motor torques for the current state and advance one time step."""
        self.rotor_angle, self.motor_velocity = self.map.motor_state(*self.joint_state())
        self.motor_torque = np.array(
            [m.torque(a, v) for m, a, v in zip(self.motors, self.rotor_angle, self.motor_velocity)]
        )
        self.data.ctrl[:] = self.map.joint_torque(self.motor_torque)
        mujoco.mj_step(self.model, self.data)

    def run(self, link=None, imu=None, viewer: bool = True) -> None:
        """Run in real time until the viewer closes, Ctrl+C or stopping is set.

        link, a CanLink, answers the motor frames before every time step. imu,
        an Imu, sends the IMU readings at the rate of the IMU.
        """
        if not viewer:
            try:
                self._loop(link, imu, lambda: not self.stopping, contextlib.nullcontext, lambda: None)
            except KeyboardInterrupt:
                pass
            return
        with mujoco.viewer.launch_passive(self.model, self.data) as window:
            self._loop(link, imu, lambda: window.is_running() and not self.stopping, window.lock, window.sync)

    def _loop(self, link, imu, running, lock, sync) -> None:
        start = time.perf_counter() - self.data.time
        next_sync = 0.0
        imu_tick = -1
        while running():
            now = time.perf_counter() - start
            if now - self.data.time > MAX_LAG:
                start = time.perf_counter() - self.data.time
                now = self.data.time
            with lock():
                while self.data.time < now:
                    if link is not None:
                        link.service(self.rotor_angle, self.motor_velocity, self.motor_torque)
                    self.step()
                    tick = int(self.data.time * imu_module.RATE + 1e-9)
                    if imu is not None and tick != imu_tick:
                        imu.send(*self.imu_state(), self.data.time)
                        imu_tick = tick
            if now >= next_sync:
                sync()
                next_sync = now + VIEWER_PERIOD
            time.sleep(max(0.0, self.data.time - (time.perf_counter() - start)))
