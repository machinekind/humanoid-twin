import pytest

from humanoid_twin.motor import DM_J4340P, MitCommand, Motor


def test_disabled_motor_gives_no_torque():
    motor = Motor(DM_J4340P, command=MitCommand(position=1.0, kp=10.0))
    assert motor.torque(0.0, 0.0) == 0.0


def test_mit_law():
    motor = Motor(DM_J4340P, enabled=True, command=MitCommand(0.5, 1.0, 10.0, 2.0, 0.3))
    assert motor.torque(0.2, -0.5) == pytest.approx(10.0 * 0.3 + 2.0 * 1.5 + 0.3)


def test_torque_saturates_at_peak():
    motor = Motor(DM_J4340P, enabled=True, command=MitCommand(position=-10.0, kp=500.0))
    assert motor.torque(0.0, 0.0) == -DM_J4340P.peak_torque
