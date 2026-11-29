"""Key events under the kitty keyboard protocol.

With the protocol on, the terminal reports the press, repeat and release of
every key as an escape code.
"""

import re
from dataclasses import dataclass

PRESS, REPEAT, RELEASE = 1, 2, 3
SHIFT, CTRL = 1, 4

_ARROWS = {"A": "up", "B": "down", "C": "right", "D": "left"}
_SPECIAL = {27: "escape", 57441: "shift", 57447: "shift"}
_EVENT = re.compile(rb"\x1b\[([\d:;]*)([uABCD])")


@dataclass(frozen=True)
class Key:
    name: str
    modifiers: int  # bits: SHIFT, CTRL, ...
    event: int  # PRESS, REPEAT or RELEASE

    @property
    def quits(self) -> bool:
        return self.name == "escape" or (self.name == "c" and bool(self.modifiers & CTRL))


def parse(data: bytes) -> list[Key]:
    """The key events in the bytes the terminal sent."""
    return [_key(params.decode(), final.decode()) for params, final in _EVENT.findall(data)]


def _key(params: str, final: str) -> Key:
    fields = params.split(";") if params else []
    code = int(fields[0].split(":")[0]) if fields and fields[0] else 1
    modifiers, event = 1, PRESS
    if len(fields) > 1:
        parts = fields[1].split(":")
        modifiers = int(parts[0] or 1)
        event = int(parts[1]) if len(parts) > 1 else PRESS
    name = _ARROWS[final] if final in _ARROWS else _SPECIAL.get(code, chr(code).lower())
    return Key(name, modifiers - 1, event)
