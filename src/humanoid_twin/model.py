"""The Roboto Origin model of the twin: rpo.xml of RoboParty with a harness."""

from pathlib import Path

import mujoco

ROBOTO_ORIGIN = Path(__file__).resolve().parents[2] / ".cache/roboto_origin"
RPO_XML = ROBOTO_ORIGIN / "modules/rpo_description/mjcf/rpo.xml"
BASE_BODY = "base_link"
HARNESS = "harness"
# The default pose of roboparty_deploy, with the soles 3 mm above the floor.
HOME_BASE = [0.0, 0.0, 0.75, 1.0, 0.0, 0.0, 0.0]
HOME_JOINTS = {
    "left_thigh_pitch_joint": -0.1, "right_thigh_pitch_joint": -0.1,
    "left_knee_joint": 0.3, "right_knee_joint": 0.3,
    "left_ankle_pitch_joint": -0.2, "right_ankle_pitch_joint": -0.2,
    "left_arm_pitch_joint": 0.18, "right_arm_pitch_joint": 0.18,
    "left_arm_roll_joint": 0.06, "right_arm_roll_joint": -0.06,
    "left_elbow_pitch_joint": 0.78, "right_elbow_pitch_joint": 0.78,
}


def load(path: Path = RPO_XML) -> mujoco.MjModel:
    """Load rpo.xml with a home keyframe and a harness.

    Each actuator takes the joint torque as its control, which the emulated
    motors compute. The harness is a soft weld from the base to a mocap body
    at the home base pose, like the stand the robot hangs on before the
    policy starts.
    """
    spec = mujoco.MjSpec.from_file(str(path))
    for actuator in spec.actuators:
        actuator.set_to_motor()
        actuator.ctrllimited = mujoco.mjtLimited.mjLIMITED_FALSE
        actuator.forcelimited = mujoco.mjtLimited.mjLIMITED_FALSE
    spec.worldbody.add_body(name=HARNESS, mocap=True, pos=HOME_BASE[0:3], quat=HOME_BASE[3:7])
    spec.add_equality(
        name=HARNESS,
        type=mujoco.mjtEq.mjEQ_WELD,
        objtype=mujoco.mjtObj.mjOBJ_BODY,
        name1=BASE_BODY,
        name2=HARNESS,
        data=[0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0],
        solref=[0.05, 1],
    )
    model = spec.compile()
    qpos = model.qpos0.copy()
    qpos[0:7] = HOME_BASE
    for joint, angle in HOME_JOINTS.items():
        qpos[model.joint(joint).qposadr[0]] = angle
    spec.add_key(name="home", qpos=qpos)
    return spec.compile()
