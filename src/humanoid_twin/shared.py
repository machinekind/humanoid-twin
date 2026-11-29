"""The state that the twin shares with viewers, in a memory-mapped file.

The twin writes the time and the joint positions. A viewer writes which
equality constraints, such as the harness, are active.
"""

from pathlib import Path

import mujoco
import numpy as np


class SharedState:
    def __init__(self, path: Path, model: mujoco.MjModel, create: bool):
        size = 1 + model.nq + model.neq
        if create:
            self._array = np.memmap(path, dtype=np.float64, mode="w+", shape=(size,))
        else:
            self._array = np.memmap(path, dtype=np.float64, mode="r+")
            if self._array.size != size:
                raise ValueError(f"{path} does not match the model")
        self.time = self._array[0:1]
        self.qpos = self._array[1 : 1 + model.nq]
        self.eq_active = self._array[1 + model.nq :]
