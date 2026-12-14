"""The relay in the VM on macOS, which passes the shared state of the running
twin to the view on the Mac."""

import sys

from humanoid_twin import relay
from humanoid_twin.description import model as body_model
from humanoid_twin.session import Session, TwinNotRunning


def run() -> None:
    """Answer the view through stdin and stdout until it stops asking or the
    twin stops. Without a twin, it ends at once, which tells the view."""
    session = Session()
    try:
        state = session.attach(body_model.load())
    except TwinNotRunning:
        return
    relay.serve(state, lambda: session.running_pid() is not None, sys.stdin.buffer, sys.stdout.buffer)
