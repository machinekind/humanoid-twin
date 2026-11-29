import numpy as np
import pytest

from humanoid_twin.description.ankle import Linkage, _rot_x, _rot_y

POSES = [(p, r) for p in np.linspace(-0.6, 0.6, 7) for r in np.linspace(-0.2, 0.2, 5)]


@pytest.mark.parametrize("left", [True, False])
def test_zero_pose_gives_zero_motor_angles(left):
    np.testing.assert_allclose(Linkage(left).motor_angles(0.0, 0.0), 0.0, atol=1e-12)


@pytest.mark.parametrize("left", [True, False])
@pytest.mark.parametrize("pitch, roll", POSES)
def test_rods_keep_their_length(left, pitch, roll):
    linkage = Linkage(left)
    foot = _rot_y(pitch) @ _rot_x(roll)
    for rod, angle in zip(linkage._rods, linkage.motor_angles(pitch, roll), strict=True):
        crank_end = rod.axis + _rot_y(angle) @ (rod.crank_end - rod.axis)
        assert np.linalg.norm(crank_end - foot @ rod.foot_point) == pytest.approx(rod.length)


@pytest.mark.parametrize("pitch, roll", POSES)
def test_legs_are_mirrored(pitch, roll):
    np.testing.assert_allclose(
        Linkage(False).motor_angles(pitch, roll), Linkage(True).motor_angles(pitch, -roll), atol=1e-12
    )


def test_pitch_turns_both_motors_equally_at_zero():
    np.testing.assert_allclose(Linkage(True).jacobian(0.0, 0.0)[:, 0], [1.0, 1.0], atol=1e-6)
