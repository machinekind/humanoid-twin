"""A virtual gamepad.

The pad is a uinput device with the buttons and axes of an Xbox pad, in the
order the Linux joystick interface gives them: A, B, X and Y are buttons 0
to 3, LT is axis 2, the right stick axes 3 and 4 and RT axis 5. joy_node of
the robot software reads it like a real pad.
"""

import os
from dataclasses import dataclass

from evdev import AbsInfo, UInput, ecodes

BUTTONS = {
    "a": ecodes.BTN_A,
    "b": ecodes.BTN_B,
    "x": ecodes.BTN_X,
    "y": ecodes.BTN_Y,
}
STICK = AbsInfo(value=0, min=-32767, max=32767, fuzz=16, flat=128, resolution=0)
TRIGGER = AbsInfo(value=0, min=0, max=1023, fuzz=0, flat=0, resolution=0)
CAPABILITIES = {
    ecodes.EV_KEY: [
        ecodes.BTN_A,
        ecodes.BTN_B,
        ecodes.BTN_X,
        ecodes.BTN_Y,
        ecodes.BTN_TL,
        ecodes.BTN_TR,
        ecodes.BTN_SELECT,
        ecodes.BTN_START,
        ecodes.BTN_MODE,
        ecodes.BTN_THUMBL,
        ecodes.BTN_THUMBR,
    ],
    ecodes.EV_ABS: [
        (ecodes.ABS_X, STICK),
        (ecodes.ABS_Y, STICK),
        (ecodes.ABS_Z, TRIGGER),
        (ecodes.ABS_RX, STICK),
        (ecodes.ABS_RY, STICK),
        (ecodes.ABS_RZ, TRIGGER),
    ],
}


@dataclass(frozen=True)
class Motion:
    """Forward, left and turn, each from -1 to 1."""

    forward: float = 0.0
    left: float = 0.0
    turn: float = 0.0

    def __str__(self) -> str:
        return f"forward {self.forward:+.2f}   left {self.left:+.2f}   turn {self.turn:+.2f}"


def accessible() -> bool:
    return os.access("/dev/uinput", os.W_OK)


class Gamepad:
    def __init__(self):
        self.device = UInput(CAPABILITIES, name="humanoid-twin pad", bustype=ecodes.BUS_USB)

    def button(self, name: str, pressed: bool) -> None:
        self.device.write(ecodes.EV_KEY, BUTTONS[name], int(pressed))
        self.device.syn()

    def move(self, motion: Motion) -> None:
        """Set the right stick and the triggers.

        Pushing the stick forward or left gives negative axis values, as on a
        real pad. A positive turn, to the left, pulls LT, a negative one RT.
        """
        self.device.write(ecodes.EV_ABS, ecodes.ABS_RY, round(-motion.forward * STICK.max))
        self.device.write(ecodes.EV_ABS, ecodes.ABS_RX, round(-motion.left * STICK.max))
        self.device.write(ecodes.EV_ABS, ecodes.ABS_Z, round(max(motion.turn, 0.0) * TRIGGER.max))
        self.device.write(ecodes.EV_ABS, ecodes.ABS_RZ, round(max(-motion.turn, 0.0) * TRIGGER.max))
        self.device.syn()

    def close(self) -> None:
        self.device.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
