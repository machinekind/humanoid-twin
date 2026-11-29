"""A Damiao motor in MIT mode."""

from dataclasses import dataclass, field
from enum import IntEnum


@dataclass(frozen=True)
class MotorModel:
    name: str
    # Ranges of the MIT frame fields, as the roboparty_deploy driver sets them.
    position_max: float
    velocity_max: float
    torque_max: float
    kp_max: float
    kd_max: float
    # Torque the motor delivers, the limit RoboParty trains with.
    peak_torque: float


DM_J4340P = MotorModel("DM-J4340P", 12.5, 20.0, 28.0, 500.0, 5.0, 27.0)
DM_J10010L = MotorModel("DM-J10010L", 12.5, 25.0, 200.0, 500.0, 5.0, 120.0)

# Indexed by motor_model in robot.yaml.
MODELS = (DM_J4340P, DM_J10010L)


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


@dataclass
class Motor:
    """A motor. Angles are of the rotor and include the motor's own zero."""

    model: MotorModel
    state: State = State.DISABLED
    command: MitCommand = field(default_factory=MitCommand)
    zero: float = 0.0

    def enable(self) -> None:
        if self.state == State.DISABLED:
            self.state = State.ENABLED

    def disable(self) -> None:
        if self.state == State.ENABLED:
            self.state = State.DISABLED

    def clear_error(self) -> None:
        if self.state not in (State.DISABLED, State.ENABLED):
            self.state = State.DISABLED

    def set_zero(self, rotor_angle: float) -> None:
        """Make the current rotor angle read as zero."""
        self.zero = rotor_angle

    def angle(self, rotor_angle: float) -> float:
        """The angle the motor reports."""
        return rotor_angle - self.zero

    def torque(self, rotor_angle: float, velocity: float) -> float:
        """Torque for the rotor angle and velocity under the last command."""
        if self.state != State.ENABLED:
            return 0.0
        c = self.command
        tau = c.kp * (c.position - self.angle(rotor_angle)) + c.kd * (c.velocity - velocity) + c.torque
        return min(max(tau, -self.model.peak_torque), self.model.peak_torque)
