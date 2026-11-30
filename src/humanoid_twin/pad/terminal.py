"""The terminal of the pad, with key releases reported through the kitty keyboard protocol."""

import os
import re
import select
import sys
import termios
import tty
from typing import TYPE_CHECKING

from humanoid_twin.pad.keys import parse

if TYPE_CHECKING:
    from humanoid_twin.pad.keys import Key

SUPPORTED = "kitty, foot, Ghostty, Alacritty or WezTerm with enable_kitty_keyboard"
# Disambiguate keys, report press, repeat and release, and report every key as an escape code.
FLAGS = 1 | 2 | 8


class UnsupportedTerminal(Exception):
    def __str__(self) -> str:
        return f"this terminal does not report key releases; run pad in {SUPPORTED}"


class Terminal:
    """Turns the protocol on while in use and restores the terminal after.

    The last line of the terminal is a status line, which other lines push up.
    """

    def __init__(self):
        self._input = sys.stdin.fileno()
        self._output = sys.stdout.fileno()

    def __enter__(self):
        self._saved = termios.tcgetattr(self._input)
        tty.setcbreak(self._input)
        if not self._supported():
            termios.tcsetattr(self._input, termios.TCSADRAIN, self._saved)
            raise UnsupportedTerminal
        os.write(self._output, f"\x1b[>{FLAGS}u".encode())
        return self

    def __exit__(self, *_):
        os.write(self._output, b"\x1b[<u")
        print()
        termios.tcsetattr(self._input, termios.TCSADRAIN, self._saved)

    def keys(self) -> list[Key]:
        """Wait for key events."""
        select.select([self._input], [], [])
        return parse(os.read(self._input, 1024))

    def line(self, text: str) -> None:
        print(f"\r\x1b[K{text}")

    def status(self, text: str) -> None:
        print(f"\r\x1b[K{text}", end="", flush=True)

    def _supported(self) -> bool:
        """Ask for the kitty keyboard flags, then for the terminal attributes,
        which every terminal answers. Only a terminal with the protocol answers both."""
        os.write(self._output, b"\x1b[?u\x1b[c")
        return re.search(rb"\x1b\[\?\d+u", self._read(timeout=1.0)) is not None

    def _read(self, timeout: float) -> bytes:
        data = b""
        while select.select([self._input], [], [], timeout)[0]:
            data += os.read(self._input, 1024)
            timeout = 0.05
        return data
