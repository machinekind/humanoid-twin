"""The files through which the processes of a running twin find each other.

The twin records its process in a PID file and shares its state in a
memory-mapped file. It writes the time and the positions of the body there,
and the viewer and the pad switch the harness through it.
"""

import contextlib
import os
import signal
import time
from collections.abc import Iterator
from pathlib import Path

import mujoco
import numpy as np

from humanoid_twin.description.model import HARNESS
from humanoid_twin.paths import CACHE
from humanoid_twin.simulation.body import Body


class TwinNotRunning(Exception):
    pass


class TwinAlreadyRunning(Exception):
    pass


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
        self._harness = model.equality(HARNESS).id

    @property
    def harness(self) -> bool:
        return bool(self.eq_active[self._harness])

    @harness.setter
    def harness(self, on: bool) -> None:
        self.eq_active[self._harness] = on


class Sharing:
    """The device that shares the body and takes the switched equality
    constraints, such as the harness, back from the shared state."""

    def __init__(self, state: SharedState, body: Body):
        self._state = state
        self._body = body
        state.eq_active[:] = body.data.eq_active

    def update(self, time: float) -> None:
        self._body.data.eq_active[:] = self._state.eq_active
        self._state.qpos[:] = self._body.data.qpos
        self._state.time[0] = time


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
        except (FileNotFoundError, ValueError):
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
