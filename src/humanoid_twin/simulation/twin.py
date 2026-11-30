"""The body driven by its motors."""

from typing import TYPE_CHECKING, Protocol

import numpy as np

if TYPE_CHECKING:
    from collections.abc import Sequence

    from humanoid_twin.simulation.actuation import Actuation
    from humanoid_twin.simulation.body import Body


class Motor(Protocol):
    def drive(self, angle: float, velocity: float) -> float:
        """Take the angle and velocity the motor reports and return its torque."""
        ...


class Twin:
    def __init__(self, body: Body, actuation: Actuation, motors: Sequence[Motor]):
        if body.actuated_joints != len(motors):
            raise ValueError(f"the body has {body.actuated_joints} actuated joints, but there are {len(motors)} motors")
        self._body = body
        self._actuation = actuation
        self._motors = motors

    @property
    def time(self) -> float:
        return self._body.time

    def step(self) -> None:
        reading = self._actuation.read(*self._body.joints())
        torque = np.array(
            [m.drive(a, v) for m, a, v in zip(self._motors, reading.angle, reading.velocity, strict=True)]
        )
        self._body.step(self._actuation.joint_torque(torque, reading))
