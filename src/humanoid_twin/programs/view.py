"""The window that shows the running twin."""

import sys

from humanoid_twin import paths, relay, viewer
from humanoid_twin.description import model as body_model
from humanoid_twin.programs import NO_TWIN, Refused
from humanoid_twin.session import Session, TwinNotRunning

# On macOS the twin runs in the VM, where this command answers for it.
RELAY = ["bash", str(paths.ROOT / "scripts/vm.sh"), "pixi", "run", "humanoid-twin", "relay"]


def run() -> None:
    """Show the running twin until the window closes or the twin stops."""
    model = body_model.load()
    if sys.platform == "darwin":
        try:
            state = relay.RemoteState(model, RELAY)
        except relay.NoAnswer as e:
            raise Refused(NO_TWIN) from e
        with state:
            viewer.watch(model, state, state.refresh)
        return
    session = Session()
    try:
        state = session.attach(model)
    except TwinNotRunning as e:
        raise Refused(NO_TWIN) from e
    viewer.watch(model, state, lambda: session.running_pid() is not None)
