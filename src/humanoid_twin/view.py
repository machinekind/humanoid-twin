"""Open the twin in the viewer with the motors holding the home pose."""

from pathlib import Path

import mujoco

from humanoid_twin import joints, model as twin_model
from humanoid_twin.motor import MitCommand
from humanoid_twin.twin import Twin

ROBOT_YAML = Path(__file__).resolve().parents[2] / ".cache/robot.yaml"


def main() -> None:
    twin = Twin(twin_model.load(), joints.load(ROBOT_YAML))
    mujoco.mj_resetDataKeyframe(twin.model, twin.data, 0)
    targets = twin.map.motor_targets(twin.joint_state()[0])
    for motor, config, target in zip(twin.motors, twin.config.motors, targets):
        motor.command = MitCommand(position=target, kp=config.kp, kd=config.kd)
        motor.enabled = True
    twin.run()


if __name__ == "__main__":
    main()
