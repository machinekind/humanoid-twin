"""The Roboto Origin model of the twin, built on the MJCF of humanoid-lab."""

from pathlib import Path

import mujoco

LAB_MODEL = (
    Path(__file__).resolve().parents[2]
    / ".cache/humanoid-lab/robots/roboto_origin/mjx/deploy_pd.xml"
)
BASE_BODY = "base_link"


def load(path: Path = LAB_MODEL) -> mujoco.MjModel:
    """Load the lab model with torque-driven joints and a harness.

    Each actuator takes the joint torque as its control, which the emulated
    motors compute. The harness is a soft weld from the base to a mocap body
    at the first keyframe's base pose, like the stand the robot hangs on
    before the policy starts. It can be switched off in the Equality panel of
    the viewer.
    """
    spec = mujoco.MjSpec.from_file(str(path))
    for actuator in spec.actuators:
        actuator.set_to_motor()
        actuator.forcelimited = mujoco.mjtLimited.mjLIMITED_FALSE
    base = list(spec.keys[0].qpos)[0:7]
    spec.worldbody.add_body(name="harness", mocap=True, pos=base[0:3], quat=base[3:7])
    spec.add_equality(
        name="harness",
        type=mujoco.mjtEq.mjEQ_WELD,
        objtype=mujoco.mjtObj.mjOBJ_BODY,
        name1=BASE_BODY,
        name2="harness",
        data=[0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0],
        solref=[0.05, 1],
    )
    return spec.compile()
