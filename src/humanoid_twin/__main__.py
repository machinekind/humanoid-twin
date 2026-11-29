"""Run the twin with its motors on CAN, for the robot software to drive."""

import argparse
from pathlib import Path

import mujoco

from humanoid_twin import joints, model as twin_model
from humanoid_twin.can_bus import CanLink
from humanoid_twin.twin import Twin

ROBOT_YAML = Path(__file__).resolve().parents[2] / ".cache/robot.yaml"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot-yaml", type=Path, default=ROBOT_YAML)
    parser.add_argument(
        "--prefix", default="twin_", help="the twin listens on <prefix><bus> for each bus of robot.yaml"
    )
    args = parser.parse_args()

    config = joints.load(args.robot_yaml)
    twin = Twin(twin_model.load(), config)
    mujoco.mj_resetDataKeyframe(twin.model, twin.data, 0)
    link = CanLink(config, twin.motors, {m.bus: args.prefix + m.bus for m in config.motors})
    try:
        twin.run(link)
    finally:
        link.close()


if __name__ == "__main__":
    main()
