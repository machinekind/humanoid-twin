import json
from subprocess import CompletedProcess

import pytest

from humanoid_twin.robot_computer import docker
from humanoid_twin.robot_computer.computer import IMU, SHARED, RobotComputer
from humanoid_twin.robot_computer.runtime import UPSTREAM, Runtime

OTHER = Runtime("test:other", "rmw_other")


@pytest.fixture
def commands(monkeypatch, tmp_path):
    commands = []
    container = {
        "State": {"Running": True},
        "Config": {"Image": UPSTREAM.image},
        "Mounts": [
            {"Destination": IMU, "Source": str(tmp_path / "imu")},
            {"Destination": SHARED, "Source": str(tmp_path)},
        ],
    }

    def run(*args):
        commands.append(args)
        return CompletedProcess(args, 0, json.dumps([container]))

    monkeypatch.setattr(docker, "run", run)
    return commands


def test_reuse_the_same_computer(commands, tmp_path):
    RobotComputer(heartbeat=tmp_path / "alive").switch_on(tmp_path / "imu")
    assert len(commands) == 1


def test_switching_runtime_does_not_replace_a_running_computer(commands, tmp_path):
    computer = RobotComputer(heartbeat=tmp_path / "alive", runtime=OTHER)
    with pytest.raises(RuntimeError, match="stop it before switching"):
        computer.switch_on(tmp_path / "imu")
    assert len(commands) == 1


def test_start_with_the_selected_image_and_middleware(monkeypatch, tmp_path):
    commands = []

    def run(*args):
        commands.append(args)
        return CompletedProcess(args, int(args[0] == "container"))

    monkeypatch.setattr(docker, "run", run)
    RobotComputer(heartbeat=tmp_path / "alive", runtime=OTHER).switch_on(tmp_path / "imu")
    assert OTHER.image in commands[-1]
    assert f"RMW_IMPLEMENTATION={OTHER.middleware}" in commands[-1]
