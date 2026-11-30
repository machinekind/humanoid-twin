"""The virtual gamepad, driven by keys held in the terminal."""

import functools

from humanoid_twin.description import model as body_model
from humanoid_twin.pad import gamepad
from humanoid_twin.pad.controller import Controller
from humanoid_twin.pad.terminal import Terminal, UnsupportedTerminal
from humanoid_twin.programs import Refused
from humanoid_twin.session import Session, TwinNotRunning

NO_UINPUT = "the pad needs write access to /dev/uinput; sudo chown $USER /dev/uinput grants it until the next reboot"


def run() -> None:
    """Drive the gamepad until Esc or Ctrl+C."""
    if not gamepad.accessible():
        raise Refused(NO_UINPUT)
    try:
        with gamepad.Gamepad() as device, Terminal() as terminal:
            Controller(device, terminal, _switch_harness).run()
    except UnsupportedTerminal as e:
        raise Refused(str(e)) from e
    except KeyboardInterrupt:
        pass


# Loaded on the first switch of the harness, so the pad starts without the model.
_model = functools.cache(body_model.load)


def _switch_harness() -> str:
    """Switch the harness of the running twin and say what it is now."""
    try:
        state = Session().attach(_model())
    except TwinNotRunning:
        return "no twin is running"
    state.harness = not state.harness
    return "harness on" if state.harness else "harness off"
