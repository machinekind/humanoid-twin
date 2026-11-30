"""The motors of the robot as robot.yaml of roboparty_deploy lists them."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import yaml

if TYPE_CHECKING:
    from pathlib import Path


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
MOTOR_MODELS = (DM_J4340P, DM_J10010L)


@dataclass(frozen=True)
class MotorConfig:
    can_id: int
    bus: str
    model: MotorModel
    sign: float
    zero_offset: float
    joint: int  # index of the actuated joint in the model


@dataclass(frozen=True)
class AnkleMotors:
    """Indices of the two motors that drive an ankle through its rods."""

    long_rod: int
    short_rod: int


@dataclass(frozen=True)
class RobotConfig:
    motors: tuple[MotorConfig, ...]
    master_id_offset: int  # a motor answers on its CAN ID plus this offset
    left_ankle: AnkleMotors
    right_ankle: AnkleMotors

    @property
    def buses(self) -> list[str]:
        return list(dict.fromkeys(m.bus for m in self.motors))


def load(path: Path) -> RobotConfig:
    with open(path) as f:
        document = yaml.safe_load(f)
    motors, robot = document["motors"], document["robot"]
    bus_of_motor = [
        bus for bus, count in zip(motors["motor_interface"], motors["motor_num"], strict=True) for _ in range(count)
    ]
    joint_of_motor = {motor: joint for joint, motor in enumerate(robot["urdf2motor"])}
    left_long, left_short, right_long, right_short = robot["close_chain_motor_idx"]
    return RobotConfig(
        motors=tuple(
            MotorConfig(
                can_id=can_id,
                bus=bus_of_motor[i],
                model=MOTOR_MODELS[motors["motor_model"][i]],
                sign=float(robot["motor_sign"][i]),
                zero_offset=float(motors["motor_zero_offset"][i]),
                joint=joint_of_motor[i],
            )
            for i, can_id in enumerate(motors["motor_id"])
        ),
        master_id_offset=motors["master_id_offset"],
        left_ankle=AnkleMotors(left_long, left_short),
        right_ankle=AnkleMotors(right_long, right_short),
    )
