"""Keys in the terminal that drive the virtual pad, held like the controls of a pad.

The terminal reports key presses and releases through the kitty keyboard
protocol. The arrows push the right stick while they are held, all the way
with Shift. Q and E turn while held. X, A, B and Y stay pressed as long as the
keys. H switches the harness of the twin. Each button press prints a line, and
the last line shows the motion.
"""

import os
import re
import select
import sys
import termios
import tty
from collections.abc import Callable
from dataclasses import dataclass

from humanoid_twin.pad.gamepad import Pad

HELP = "hold:  X A B Y  buttons   arrows  walk, Shift faster   Q E  turn   H  harness   Esc or Ctrl+C  quit"
SUPPORTED = "kitty, foot, Ghostty, Alacritty or WezTerm with enable_kitty_keyboard"
# Disambiguate keys, report press, repeat and release, and report every key as an escape code.
FLAGS = 1 | 2 | 8
PRESS, REPEAT, RELEASE = 1, 2, 3
SHIFT, CTRL = 1, 4
SLOW, FAST = 0.5, 1.0

ARROWS = {"A": "up", "B": "down", "C": "right", "D": "left"}
SPECIAL = {27: "escape", 57441: "shift", 57447: "shift"}
BUTTONS = {
    "x": "motors on / off",
    "a": "move to the default pose",
    "b": "start / pause the policy",
    "y": "gamepad or /cmd_vel control",
}
_EVENT = re.compile(rb"\x1b\[([\d:;]*)([uABCD])")


@dataclass(frozen=True)
class Key:
    name: str
    modifiers: int  # bits: SHIFT, CTRL, ...
    event: int  # PRESS, REPEAT or RELEASE


def parse(data: bytes) -> list[Key]:
    """The key events in bytes the terminal sent under the kitty keyboard protocol."""
    found = []
    for params, final in _EVENT.findall(data):
        fields = params.decode().split(";") if params else []
        code = int(fields[0].split(":")[0]) if fields and fields[0] else 1
        modifiers, event = 1, PRESS
        if len(fields) > 1:
            parts = fields[1].split(":")
            modifiers = int(parts[0] or 1)
            event = int(parts[1]) if len(parts) > 1 else PRESS
        final = final.decode()
        name = ARROWS[final] if final in ARROWS else SPECIAL.get(code, chr(code).lower())
        found.append(Key(name, modifiers - 1, event))
    return found


@dataclass(frozen=True)
class Motion:
    forward: float = 0.0
    left: float = 0.0
    turn: float = 0.0

    def __str__(self) -> str:
        return f"forward {self.forward:+.2f}   left {self.left:+.2f}   turn {self.turn:+.2f}"


def motion(held: set[str]) -> Motion:
    speed = FAST if "shift" in held else SLOW
    return Motion(
        forward=speed * (("up" in held) - ("down" in held)),
        left=speed * (("left" in held) - ("right" in held)),
        turn=float(("q" in held) - ("e" in held)),
    )


def _read(fd: int, timeout: float) -> bytes:
    data = b""
    while select.select([fd], [], [], timeout)[0]:
        data += os.read(fd, 1024)
        timeout = 0.05
    return data


def _supported(fd: int) -> bool:
    """Ask the terminal for its kitty keyboard flags, then for its attributes,
    which every terminal answers. Only a terminal with the protocol answers both."""
    os.write(sys.stdout.fileno(), b"\x1b[?u\x1b[c")
    return re.search(rb"\x1b\[\?\d+u", _read(fd, 1.0)) is not None


def drive(pad: Pad, harness: Callable[[], str]) -> None:
    """Read keys from the terminal until Esc or Ctrl+C.

    harness switches the harness of the twin and says what it did.
    """
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    tty.setcbreak(fd)
    pushed = False
    try:
        if not _supported(fd):
            raise RuntimeError(f"this terminal does not report key releases; run pad in {SUPPORTED}")
        os.write(sys.stdout.fileno(), f"\x1b[>{FLAGS}u".encode())
        pushed = True
        print(HELP)
        held: set[str] = set()
        moved = Motion()
        _status(moved)
        while True:
            select.select([fd], [], [])
            redraw = False
            for key in parse(os.read(fd, 1024)):
                if key.name == "escape" or (key.name == "c" and key.modifiers & CTRL):
                    return
                if key.event == REPEAT:
                    continue
                pressed = key.event == PRESS
                held.add(key.name) if pressed else held.discard(key.name)
                if key.name == "h" and pressed:
                    print(f"\r\x1b[K{'H':<6} {harness()}")
                    redraw = True
                if key.name in BUTTONS:
                    pad.button(key.name, pressed)
                    if pressed:
                        print(f"\r\x1b[K{key.name.upper():<6} {BUTTONS[key.name]}")
                        redraw = True
            now = motion(held)
            if now != moved:
                pad.move(now.forward, now.left, now.turn)
                moved = now
                redraw = True
            if redraw:
                _status(moved)
    finally:
        if pushed:
            pad.move(0.0, 0.0, 0.0)
            os.write(sys.stdout.fileno(), b"\x1b[<u")
            print()
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)


def _status(now: Motion) -> None:
    """Rewrite the last line with the motion."""
    print(f"\r\x1b[K{'move':<6} {now}", end="", flush=True)
