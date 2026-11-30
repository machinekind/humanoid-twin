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
        self._state = State.DISABLED
        self._command = MitCommand()
        self._zero = 0.0
        self._rotor_angle = 0.0
        self._velocity = 0.0
        self._torque = 0.0

    @property
    def state(self) -> State:
        return self._state

    @property
    def command(self) -> MitCommand:
        return self._command

    @property
    def zero(self) -> float:
        """The rotor angle that reads as zero."""
        return self._zero

    @property
    def angle(self) -> float:
        return self._rotor_angle - self._zero

    @property
    def velocity(self) -> float:
        return self._velocity

    @property
    def torque(self) -> float:
        return self._torque

    def drive(self, rotor_angle: float, velocity: float) -> float:
        """Take the rotor angle and velocity and return the torque."""
        self._rotor_angle = rotor_angle
        self._velocity = velocity
        self._torque = self._mit_torque() if self._state == State.ENABLED else 0.0
        return self._torque

    def _mit_torque(self) -> float:
        c = self._command
        torque = c.kp * (c.position - self.angle) + c.kd * (c.velocity - self._velocity) + c.torque
        return min(max(torque, -self.model.peak_torque), self.model.peak_torque)

    def follow(self, command: MitCommand) -> None:
        """Apply the MIT law to this command from now on."""
        self._command = command

    def enable(self) -> None:
        if self._state == State.DISABLED:
            self._state = State.ENABLED

    def disable(self) -> None:
        if self._state == State.ENABLED:
            self._state = State.DISABLED

    def clear_error(self) -> None:
        if self._state not in (State.DISABLED, State.ENABLED):
            self._state = State.DISABLED

    def set_zero(self) -> None:
        """Make the current rotor angle read as zero."""
        self._zero = self._rotor_angle
