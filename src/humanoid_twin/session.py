"""The files through which the processes of a running twin find each other.

The twin records its process in a PID file and shares its state in a
memory-mapped file. It writes the time and the pose of the body there, and
the viewer and the pad switch the harness through it.
"""

import contextlib
import os
import signal
import time
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from humanoid_twin.paths import CACHE

if TYPE_CHECKING:
    from collections.abc import Iterator

    import mujoco

    from humanoid_twin.simulation.body import Body


class TwinNotRunning(Exception):
    pass


class TwinAlreadyRunning(Exception):
    pass


class SharedState:
    """The time, the harness and the pose of the body, in a memory-mapped file."""

    _TIME, _HARNESS, _POSE = 0, 1, 2

    def __init__(self, path: Path, model: mujoco.MjModel, create: bool):
        size = self._POSE + model.nq
        if create:
            self._array = np.memmap(path, dtype=np.float64, mode="w+", shape=(size,))
        else:
            self._array = np.memmap(path, dtype=np.float64, mode="r+")
            if self._array.size != size:
                raise ValueError(f"{path} does not match the model")

    @property
    def time(self) -> float:
        return float(self._array[self._TIME])

    def pose(self) -> np.ndarray:
        """The positions of the base and all joints, as qpos of the model."""
        return self._array[self._POSE :].copy()

    def publish(self, time: float, pose: np.ndarray) -> None:
        self._array[self._POSE :] = pose
        self._array[self._TIME] = time

    @property
    def harness(self) -> bool:
        return bool(self._array[self._HARNESS])

    @harness.setter
    def harness(self, on: bool) -> None:
        self._array[self._HARNESS] = on


class Sharing:
    """The device that shares the body and takes the harness back from the
    shared state."""

    def __init__(self, state: SharedState, body: Body):
        self._state = state
        self._body = body
        state.harness = body.harness

    def update(self, time: float) -> None:
        self._body.harness = self._state.harness
        self._state.publish(time, self._body.pose())


class Session:
    def __init__(self, directory: Path = CACHE):
        self.pid_file = directory / "twin.pid"
        self.state_file = directory / "twin.state"
        self.imu_link = directory / "ttyIMU"

    def running_pid(self) -> int | None:
        """The process of the running twin."""
        try:
            pid = int(self.pid_file.read_text())
            command = Path(f"/proc/{pid}/cmdline").read_bytes()
        except FileNotFoundError, ValueError:
            return None
        return pid if b"humanoid" in command else None

    @contextlib.contextmanager
    def host(self, model: mujoco.MjModel) -> Iterator[SharedState]:
        """Record this process as the running twin and share its state."""
        pid = self.running_pid()
        if pid is not None:
            raise TwinAlreadyRunning(pid)
        self.pid_file.parent.mkdir(parents=True, exist_ok=True)
        self.pid_file.write_text(str(os.getpid()))
        try:
            yield SharedState(self.state_file, model, create=True)
        finally:
            self.state_file.unlink(missing_ok=True)
            self.pid_file.unlink(missing_ok=True)

    def attach(self, model: mujoco.MjModel) -> SharedState:
        """The shared state of the running twin."""
        if self.running_pid() is None or not self.state_file.exists():
            raise TwinNotRunning
        return SharedState(self.state_file, model, create=False)

    def stop(self, timeout: float) -> int | None:
        """Stop the running twin and return its process, or None if no twin runs."""
        pid = self.running_pid()
        if pid is None:
            return None
        os.kill(pid, signal.SIGTERM)
        deadline = time.monotonic() + timeout
        while _alive(pid):
            if time.monotonic() > deadline:
                raise TimeoutError(f"process {pid} did not stop within {timeout} s")
            time.sleep(0.1)
        return pid


def _alive(pid: int) -> bool:
    """Whether the process exists and has not exited, as a zombie has."""
    try:
        status = Path(f"/proc/{pid}/status").read_text()
    except FileNotFoundError:
        return False
    return "State:\tZ" not in status
