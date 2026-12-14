import sys

import pytest

from humanoid_twin.description import model as body_model
from humanoid_twin.relay import NoAnswer, RemoteState
from humanoid_twin.session import SharedState, Sharing
from humanoid_twin.simulation.body import Body

MODEL = body_model.load()
# The relay in a process of its own, as in the VM. The twin runs while the file "running" exists.
RELAY = """
import sys
from pathlib import Path
from humanoid_twin import relay
from humanoid_twin.description import model as body_model
from humanoid_twin.session import SharedState
directory = Path(sys.argv[1])
state = SharedState(directory / "twin.state", body_model.load(), create=False)
relay.serve(state, (directory / "running").exists, sys.stdin.buffer, sys.stdout.buffer)
"""


@pytest.fixture
def twin(tmp_path):
    body = Body(MODEL)
    sharing = Sharing(SharedState(tmp_path / "twin.state", MODEL, create=True), body)
    (tmp_path / "running").touch()
    return body, sharing, tmp_path


def relayed(directory) -> RemoteState:
    return RemoteState(MODEL, [sys.executable, "-c", RELAY, str(directory)])


def test_the_view_sees_the_time_and_pose_of_the_body(twin):
    body, sharing, directory = twin
    body.step(MODEL.nu * [0.0])
    sharing.update(body.time)
    with relayed(directory) as seen:
        assert seen.time == body.time
        assert (seen.pose() == body.pose()).all()
        assert seen.harness == body.harness


def test_the_view_switches_the_harness_of_the_body(twin):
    body, sharing, directory = twin
    with relayed(directory) as seen:
        seen.harness = not body.harness
        sharing.update(0.0)
        assert body.harness == seen.harness


def test_the_view_sees_the_twin_stop(twin):
    _, _, directory = twin
    with relayed(directory) as seen:
        assert seen.refresh()
        (directory / "running").unlink()
        assert not seen.refresh()


def test_without_a_twin_the_relay_does_not_answer(twin):
    _, _, directory = twin
    (directory / "running").unlink()
    with pytest.raises(NoAnswer):
        relayed(directory)
