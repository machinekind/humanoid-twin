import subprocess

import pytest
from click.testing import CliRunner

from humanoid_twin import cli
from humanoid_twin.robot_computer import docker
from humanoid_twin.robot_computer.runtime import RUNTIMES, UPSTREAM


def test_robot_defaults_to_upstream(monkeypatch):
    selected = []
    monkeypatch.setattr(cli.robot, "run", lambda runtime, *_: selected.append(runtime))
    result = CliRunner().invoke(cli.main, ["robot"])
    assert result.exit_code == 0
    assert selected == [UPSTREAM]


def test_unknown_runtime_is_rejected_before_startup():
    result = CliRunner().invoke(cli.main, ["robot", "--runtime", "unknown"])
    assert result.exit_code == 2
    assert "Invalid value for '--runtime'" in result.output


@pytest.mark.parametrize(("name", "middleware"), [("dds", "rmw_cyclonedds_cpp"), ("zenoh", "rmw_zenoh_cpp")])
def test_robot_builds_the_selected_inference_revision(monkeypatch, name, middleware):
    builds = []
    monkeypatch.setattr(cli.robot, "run", lambda runtime, *_: runtime.prepare())
    monkeypatch.setattr(docker, "command", lambda: ["docker"])
    monkeypatch.setattr(subprocess, "run", lambda command, check: builds.append(command))
    result = CliRunner().invoke(cli.main, ["robot", "--runtime", name])
    assert result.exit_code == 0
    runtime = RUNTIMES[name]
    assert runtime.middleware == middleware
    assert runtime.image in builds[0]
    assert f"INFERENCE_REVISION={runtime.inference_revision}" in builds[0]


def test_images_are_distinct():
    assert len({runtime.image for runtime in RUNTIMES.values()}) == len(RUNTIMES)
