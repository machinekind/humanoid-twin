"""Open the robot in the MuJoCo viewer, held by the harness in its home pose."""

import mujoco
import mujoco.viewer

from humanoid_twin import model as twin_model


def main() -> None:
    model = twin_model.load()
    data = mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model, data, 0)
    mujoco.viewer.launch(model, data)


if __name__ == "__main__":
    main()
