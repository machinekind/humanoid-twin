"""A Damiao motor in MIT mode."""

from dataclasses import dataclass
from enum import IntEnum

from humanoid_twin.description.robot_config import MotorModel


class State(IntEnum):
    """The motor state that every reply carries. An error disables the motor."""

    DISABLED = 0x0
    ENABLED = 0x1
    OVERVOLTAGE = 0x8
    UNDERVOLTAGE = 0x9
    OVERCURRENT = 0xA
    DRIVER_OVERHEATING = 0xB
    COIL_OVERHEATING = 0xC
    LOST_COMMUNICATION = 0xD
    OVERLOAD = 0xE


@dataclass
class MitCommand:
    position: float = 0.0
    velocity: float = 0.0
    kp: float = 0.0
    kd: float = 0.0
    torque: float = 0.0


class Motor:
    """A motor that applies the MIT law to the last command while it is enabled.

    It reports angles from the zero set on it, so an angle includes no zero
    offset of robot.yaml.
    """

    def __init__(self, model: MotorModel):
        self.model = model
        self.state = State.DISABLED
        self.command = MitCommand()
        self.zero = 0.0
        self._rotor_angle = 0.0
        self.velocity = 0.0
        self.torque = 0.0

    @property
    def angle(self) -> float:
        return self._rotor_angle - self.zero

    def drive(self, rotor_angle: float, velocity: float) -> float:
        """Take the rotor angle and velocity and return the torque."""
        self._rotor_angle = rotor_angle
        self.velocity = velocity
        self.torque = self._mit_torque() if self.state == State.ENABLED else 0.0
        return self.torque

    def _mit_torque(self) -> float:
        c = self.command
        torque = c.kp * (c.position - self.angle) + c.kd * (c.velocity - self.velocity) + c.torque
        return min(max(torque, -self.model.peak_torque), self.model.peak_torque)

    def enable(self) -> None:
        if self.state == State.DISABLED:
            self.state = State.ENABLED

    def disable(self) -> None:
        if self.state == State.ENABLED:
            self.state = State.DISABLED

    def clear_error(self) -> None:
        if self.state not in (State.DISABLED, State.ENABLED):
            self.state = State.DISABLED

    def set_zero(self) -> None:
        """Make the current rotor angle read as zero."""
        self.zero = self._rotor_angle
