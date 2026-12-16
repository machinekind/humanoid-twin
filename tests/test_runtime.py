from click.testing import CliRunner

from humanoid_twin import cli
from humanoid_twin.robot_computer.runtime import UPSTREAM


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
