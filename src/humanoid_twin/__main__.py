"""Run the twin with its motors on CAN and its IMU on a pseudo-terminal, for
the robot software to drive."""

import argparse
from pathlib import Path

import mujoco

from humanoid_twin import joints, model as twin_model
from humanoid_twin.can_bus import CanLink
from humanoid_twin.imu import Imu
from humanoid_twin.twin import Twin

CACHE = Path(__file__).resolve().parents[2] / ".cache"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot-yaml", type=Path, default=CACHE / "robot.yaml")
    parser.add_argument(
        "--prefix", default="twin_", help="the twin listens on <prefix><bus> for each bus of robot.yaml"
    )
    parser.add_argument(
        "--imu", type=Path, default=CACHE / "ttyIMU", help="symlink to the pseudo-terminal of the IMU"
    )
    args = parser.parse_args()

    config = joints.load(args.robot_yaml)
    twin = Twin(twin_model.load(), config)
    mujoco.mj_resetDataKeyframe(twin.model, twin.data, 0)
    link = CanLink(config, twin.motors, {m.bus: args.prefix + m.bus for m in config.motors})
    imu = Imu(args.imu)
    print(f"IMU on {imu.path}")
    try:
        twin.run(link, imu)
    finally:
        imu.close()
        link.close()


if __name__ == "__main__":
    main()
