import pytest

from humanoid_twin.description import model as body_model
from humanoid_twin.session import Session, SharedState, Sharing, TwinNotRunning
from humanoid_twin.simulation.body import Body

MODEL = body_model.load()


@pytest.fixture
def shared(tmp_path):
    body = Body(MODEL)
    path = tmp_path / "twin.state"
    sharing = Sharing(SharedState(path, MODEL, create=True), body)
    return body, sharing, SharedState(path, MODEL, create=False)


def test_another_process_sees_the_time_and_pose_of_the_body(shared):
    body, sharing, seen = shared
    body.step(MODEL.nu * [0.0])
    sharing.update(body.time)
    assert seen.time == body.time
    assert (seen.pose() == body.pose()).all()


def test_another_process_switches_the_harness_of_the_body(shared):
    body, sharing, seen = shared
    assert seen.harness == body.harness
    seen.harness = not body.harness
    sharing.update(0.0)
    assert body.harness == seen.harness


def test_a_state_file_of_another_model_is_refused(tmp_path):
    path = tmp_path / "twin.state"
    path.write_bytes(bytes(8))
    with pytest.raises(ValueError):
        SharedState(path, MODEL, create=False)


def test_without_a_twin_there_is_nothing_to_attach_to_or_stop(tmp_path):
    session = Session(tmp_path)
    with pytest.raises(TwinNotRunning):
        session.attach(MODEL)
    assert session.stop(timeout=1.0) is None
