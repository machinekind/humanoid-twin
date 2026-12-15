import subprocess

import pytest
from click.testing import CliRunner
from walk import run

from humanoid_twin.robot_computer.runtime import RUNTIMES, Runtime


@pytest.mark.parametrize("name", RUNTIMES)
def test_walk_uses_the_selected_image_and_cleans_up_its_own_network(monkeypatch, name):
    commands = []
    prepared = []
    selected = RUNTIMES[name]

    def docker(*args):
        commands.append(args)
        return subprocess.CompletedProcess(args, 0, "container-id\n" if args[0] == "run" else "123\n")

    def walk(root, container, process, runtime):
        assert (container, process, runtime) == ("container-id", "123", selected)
        raise RuntimeError("walk interrupted")

    monkeypatch.setattr(Runtime, "prepare", lambda self: prepared.append(self))
    monkeypatch.setattr(run.docker, "run", docker)
    monkeypatch.setattr(run, "walk", walk)
    result = CliRunner().invoke(run.main, ["--runtime", name])
    assert str(result.exception) == "walk interrupted"
    assert prepared == [selected]
    assert selected.image in commands[0]
    assert commands[-1] == ("rm", "-f", "container-id")
