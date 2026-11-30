"""The window that shows the running twin."""

from humanoid_twin import viewer
from humanoid_twin.description import model as body_model
from humanoid_twin.programs import NO_TWIN, Refused
from humanoid_twin.session import Session, TwinNotRunning


def run() -> None:
    """Show the running twin until the window closes or the twin stops."""
    session = Session()
    model = body_model.load()
    try:
        state = session.attach(model)
    except TwinNotRunning as e:
        raise Refused(NO_TWIN) from e
    viewer.watch(model, state, lambda: session.running_pid() is not None)
