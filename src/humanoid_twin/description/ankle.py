"""The rod linkage that turns two motors into ankle pitch and roll.

Each motor turns a crank about the y axis. A rod joins the end of the crank to
a point on the foot. The foot rotates in pitch about y and then in roll
about x. Lengths are in millimetres and angles in radians. At zero pitch and
roll both motor angles are zero. The dimensions are those of the linkage
model in decouple_rpo.hpp of roboparty_deploy.
"""

from dataclasses import dataclass

import numpy as np

CRANK = 20.0  # from the motor axis to the rod joint
LONG_ROD = 180.0  # also the height of the long-rod motor axis above the ankle
SHORT_ROD = 110.0  # also the height of the short-rod motor axis above the ankle
FOOT_LEVER = 20.0  # from the ankle to the rod joints on the foot, along x
SPACING = 42.35  # from the middle of the leg to the plane of the rods, along y
STEP = 1e-6  # of the central differences of the Jacobian


@dataclass(frozen=True)
class Rod:
    axis: np.ndarray  # motor axis point A
    crank_end: np.ndarray  # crank end B at motor angle zero
    foot_point: np.ndarray  # rod end C on the foot at zero pitch and roll
    length: float


def _rods(side: float) -> tuple[Rod, Rod]:
    y = side * SPACING
    long = Rod(
        axis=np.array([0.0, y, LONG_ROD]),
        crank_end=np.array([-CRANK, y, LONG_ROD]),
        foot_point=np.array([-FOOT_LEVER, y, 0.0]),
        length=LONG_ROD,
    )
    short = Rod(
        axis=np.array([0.0, y, SHORT_ROD]),
        crank_end=np.array([CRANK, y, SHORT_ROD]),
        foot_point=np.array([FOOT_LEVER, y, 0.0]),
        length=SHORT_ROD,
    )
    return long, short


def _rot_x(a: float) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])


def _rot_y(a: float) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def _crank_angle(rod: Rod, foot: np.ndarray) -> float:
    """Motor angle that puts the rod end on the foot point.

    The crank end is A + R_y(t)·d with d = B - A, so |B - C| = L reduces to
    P·cos t + Q·sin t = K. Of its two roots, the one nearer zero is the
    assembled branch.
    """
    d = rod.crank_end - rod.axis
    u = foot @ rod.foot_point - rod.axis
    p = u[0] * d[0] + u[2] * d[2]
    q = u[0] * d[2] - u[2] * d[0]
    k = (d @ d + u @ u - rod.length**2) / 2.0
    r = np.hypot(p, q)
    phase = np.arctan2(q, p)
    spread = np.arccos(np.clip(k / r, -1.0, 1.0))
    roots = np.angle(np.exp(1j * (phase + np.array([spread, -spread]))))
    return float(roots[np.argmin(np.abs(roots))])


class Linkage:
    """The ankle linkage of one leg."""

    def __init__(self, left: bool):
        self._rods = _rods(1.0 if left else -1.0)

    def motor_angles(self, pitch: float, roll: float) -> np.ndarray:
        """Angles of the long-rod and short-rod motors."""
        foot = _rot_y(pitch) @ _rot_x(roll)
        return np.array([_crank_angle(rod, foot) for rod in self._rods])

    def jacobian(self, pitch: float, roll: float) -> np.ndarray:
        """d(motor angles) / d(pitch, roll), by central differences."""
        return np.column_stack(
            [
                (self.motor_angles(pitch + STEP, roll) - self.motor_angles(pitch - STEP, roll)) / (2 * STEP),
                (self.motor_angles(pitch, roll + STEP) - self.motor_angles(pitch, roll - STEP)) / (2 * STEP),
            ]
        )
