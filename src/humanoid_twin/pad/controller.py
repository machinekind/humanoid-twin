"""Keys held in the terminal, turned into the controls of the gamepad.

The arrows push the right stick while they are held, all the way with Shift.
Q and E turn while held. X, A, B and Y stay pressed as long as the keys. H
switches the harness of the twin.
"""

from typing import TYPE_CHECKING

from humanoid_twin.pad.gamepad import Motion
from humanoid_twin.pad.keys import PRESS, REPEAT

if TYPE_CHECKING:
    from collections.abc import Callable

    from humanoid_twin.pad.gamepad import Gamepad
    from humanoid_twin.pad.keys import Key
    from humanoid_twin.pad.terminal import Terminal

HELP = "hold:  X A B Y  buttons   arrows  walk, Shift faster   Q E  turn   H  harness   Esc or Ctrl+C  quit"
SLOW, FAST = 0.5, 1.0
BUTTONS = {
    "x": "motors on / off",
    "a": "move to the default pose",
    "b": "start / pause the policy",
    "y": "gamepad or /cmd_vel control",
}


def motion_of(held: set[str]) -> Motion:
    speed = FAST if "shift" in held else SLOW
    return Motion(
        forward=speed * (("up" in held) - ("down" in held)),
        left=speed * (("left" in held) - ("right" in held)),
        turn=float(("q" in held) - ("e" in held)),
    )


class Controller:
    def __init__(self, gamepad: Gamepad, terminal: Terminal, switch_harness: Callable[[], str]):
        self._gamepad = gamepad
        self._terminal = terminal
        self._switch_harness = switch_harness
        self._held: set[str] = set()
        self._motion = Motion()

    def run(self) -> None:
        """Drive the gamepad until Esc or Ctrl+C."""
        self._terminal.line(HELP)
        self._show_motion()
        try:
            while self._handle(self._terminal.keys()):
                pass
        finally:
            self._gamepad.move(Motion())

    def _handle(self, keys: list[Key]) -> bool:
        """Act on key events. Says whether to go on."""
        for key in keys:
            if key.quits:
                return False
            if key.event == PRESS:
                self._press(key)
            elif key.event != REPEAT:
                self._release(key)
        motion = motion_of(self._held)
        if motion != self._motion:
            self._motion = motion
            self._gamepad.move(motion)
            self._show_motion()
        return True

    def _press(self, key: Key) -> None:
        self._held.add(key.name)
        if key.name == "h":
            self._terminal.line(f"{'H':<6} {self._switch_harness()}")
            self._show_motion()
        if key.name in BUTTONS:
            self._gamepad.button(key.name, True)
            self._terminal.line(f"{key.name.upper():<6} {BUTTONS[key.name]}")
            self._show_motion()

    def _release(self, key: Key) -> None:
        self._held.discard(key.name)
        if key.name in BUTTONS:
            self._gamepad.button(key.name, False)

    def _show_motion(self) -> None:
        self._terminal.status(f"{'move':<6} {self._motion}")
