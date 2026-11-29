"""The body driven by its motors."""

from collections.abc import Sequence
from typing import Protocol

import numpy as np

from humanoid_twin.simulation.actuation import Actuation
from humanoid_twin.simulation.body import Body


class Motor(Protocol):
    def drive(self, angle: float, velocity: float) -> float:
        """Take the angle and velocity the motor reports and return its torque."""
        ...


class Twin:
    def __init__(self, body: Body, actuation: Actuation, motors: Sequence[Motor]):
        if body.model.nu != len(motors):
            raise ValueError(f"the model has {body.model.nu} actuators, but there are {len(motors)} motors")
        self.body = body
        self._actuation = actuation
        self._motors = motors

    def step(self) -> None:
        reading = self._actuation.read(*self.body.joints())
        torque = np.array([m.drive(a, v) for m, a, v in zip(self._motors, reading.angle, reading.velocity)])
        self.body.step(self._actuation.joint_torque(torque, reading))
