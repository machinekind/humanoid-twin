"""A Damiao motor in MIT mode."""

from dataclasses import dataclass, field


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


@dataclass
class MitCommand:
    position: float = 0.0
    velocity: float = 0.0
    kp: float = 0.0
    kd: float = 0.0
    torque: float = 0.0


@dataclass
class Motor:
    model: MotorModel
    enabled: bool = False
    command: MitCommand = field(default_factory=MitCommand)

    def torque(self, angle: float, velocity: float) -> float:
        """Torque for the motor angle and velocity under the last command."""
        if not self.enabled:
            return 0.0
        c = self.command
        tau = c.kp * (c.position - angle) + c.kd * (c.velocity - velocity) + c.torque
        return min(max(tau, -self.model.peak_torque), self.model.peak_torque)
