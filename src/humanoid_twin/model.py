"""The Roboto Origin model of the twin, built on the MJCF of humanoid-lab."""

from pathlib import Path

import mujoco

LAB_MODEL = (
    Path(__file__).resolve().parents[2]
    / ".cache/humanoid-lab/robots/roboto_origin/mjx/deploy_pd.xml"
)
BASE_BODY = "base_link"
IMU_SITE = "imu"
HARNESS = "harness"


def load(path: Path = LAB_MODEL) -> mujoco.MjModel:
    """Load the lab model with torque-driven joints, IMU sensors and a harness.

    Each actuator takes the joint torque as its control, which the emulated
    motors compute. The sensors imu_quat, imu_gyro and imu_acc measure at the
    IMU site. The harness is a soft weld from the base to a mocap body
    at the first keyframe's base pose, like the stand the robot hangs on
    before the policy starts. It can be switched off in the Equality section of
    the viewer.
    """
    spec = mujoco.MjSpec.from_file(str(path))
    for actuator in spec.actuators:
        actuator.set_to_motor()
        actuator.forcelimited = mujoco.mjtLimited.mjLIMITED_FALSE
    for name, sensor in (
        ("imu_quat", mujoco.mjtSensor.mjSENS_FRAMEQUAT),
        ("imu_gyro", mujoco.mjtSensor.mjSENS_GYRO),
        ("imu_acc", mujoco.mjtSensor.mjSENS_ACCELEROMETER),
    ):
        spec.add_sensor(name=name, type=sensor, objtype=mujoco.mjtObj.mjOBJ_SITE, objname=IMU_SITE)
    base = list(spec.keys[0].qpos)[0:7]
    spec.worldbody.add_body(name=HARNESS, mocap=True, pos=base[0:3], quat=base[3:7])
    spec.add_equality(
        name=HARNESS,
        type=mujoco.mjtEq.mjEQ_WELD,
        objtype=mujoco.mjtObj.mjOBJ_BODY,
        name1=BASE_BODY,
        name2=HARNESS,
        data=[0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0],
        solref=[0.05, 1],
    )
    return spec.compile()
