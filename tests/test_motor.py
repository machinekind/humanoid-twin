import pytest

from humanoid_twin.description.robot_config import DM_J4340P
from humanoid_twin.devices.damiao.motor import MitCommand, Motor


def enabled_motor(command: MitCommand) -> Motor:
    motor = Motor(DM_J4340P)
    motor.follow(command)
    motor.enable()
    return motor


def test_a_disabled_motor_gives_no_torque():
    motor = Motor(DM_J4340P)
    motor.follow(MitCommand(position=1.0, kp=10.0, torque=2.0))
    assert motor.drive(0.0, 0.0) == 0.0


def test_an_enabled_motor_applies_the_mit_law():
    motor = enabled_motor(MitCommand(position=0.5, velocity=1.0, kp=10.0, kd=2.0, torque=0.5))
    assert motor.drive(0.3, 0.25) == pytest.approx(10.0 * 0.2 + 2.0 * 0.75 + 0.5)


def test_the_torque_stops_at_the_peak_torque_of_the_model():
    motor = enabled_motor(MitCommand(position=1.0, kp=500.0))
    assert motor.drive(0.0, 0.0) == DM_J4340P.peak_torque
    assert motor.drive(2.0, 0.0) == -DM_J4340P.peak_torque


def test_the_motor_reports_its_last_angle_velocity_and_torque():
    motor = enabled_motor(MitCommand(torque=1.5))
    motor.drive(0.3, -0.2)
    assert (motor.angle, motor.velocity, motor.torque) == (0.3, -0.2, 1.5)


def test_after_set_zero_angles_count_from_the_rotor_angle_then():
    motor = enabled_motor(MitCommand(position=0.0, kp=10.0))
    motor.drive(0.4, 0.0)
    motor.set_zero()
    assert motor.angle == 0.0
    assert motor.drive(0.5, 0.0) == pytest.approx(-1.0)
    assert motor.angle == pytest.approx(0.1)


def test_disable_drops_the_torque():
    motor = enabled_motor(MitCommand(torque=1.0))
    motor.disable()
    assert motor.drive(0.0, 0.0) == 0.0
