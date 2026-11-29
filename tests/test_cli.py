import mujoco

from humanoid_twin import cli
from humanoid_twin.shared import SharedState

MODEL = """<mujoco><worldbody><body name="b"><freejoint/><geom size=".1"/></body>
<body name="harness" mocap="true"/></worldbody>
<equality><weld name="harness" body1="b" body2="harness"/></equality></mujoco>"""


def test_switch_harness(tmp_path, monkeypatch):
    model = mujoco.MjModel.from_xml_string(MODEL)
    state_file = tmp_path / "twin.state"
    state = SharedState(state_file, model, create=True)
    state.eq_active[:] = 1.0
    monkeypatch.setattr(cli, "STATE_FILE", state_file)
    monkeypatch.setattr(cli, "_model", lambda: model)
    monkeypatch.setattr(cli, "_running_pid", lambda: 1)
    assert cli._switch_harness() == "harness off"
    assert state.eq_active[0] == 0.0
    assert cli._switch_harness() == "harness on"


def test_switch_harness_without_a_twin(monkeypatch):
    monkeypatch.setattr(cli, "_running_pid", lambda: None)
    assert cli._switch_harness() == "no twin is running"
