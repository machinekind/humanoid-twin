"""The shared state of a twin in the VM on macOS, passed to the view on the Mac.

The shared state is a memory-mapped file, which a process on the Mac cannot
map from the VM. So the view starts a relay in the VM and exchanges the state
with it through the standard streams of that command. Once per frame, the view
sends a request, which may switch the harness, and the relay answers with the
time, the harness and the pose. The relay ends when the twin stops.
"""

import contextlib
import subprocess
from typing import IO, TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from collections.abc import Callable

    import mujoco

    from humanoid_twin.session import SharedState

READ, HARNESS_OFF, HARNESS_ON = b".", b"0", b"1"
CLOSE_TIMEOUT = 5.0


def serve(state: SharedState, twin_running: Callable[[], bool], requests: IO[bytes], answers: IO[bytes]) -> None:
    """Answer the requests of a view until it stops asking or the twin stops."""
    while (request := requests.read(1)) and twin_running():
        if request != READ:
            state.harness = request == HARNESS_ON
        answers.write(np.concatenate(([state.time, state.harness], state.pose())).tobytes())
        answers.flush()


class NoAnswer(Exception):
    """The relay ended before its first answer, so no twin runs."""


class RemoteState:
    """The shared state of the twin in the VM, as the relay command reports it.

    It has the time, the pose and the harness of a SharedState, as of the last
    answer of the relay.
    """

    def __init__(self, model: mujoco.MjModel, command: list[str]):
        self._size = 2 + model.nq
        self._relay = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self._last = np.zeros(self._size)
        if not self.refresh():
            self.close()
            raise NoAnswer

    def refresh(self) -> bool:
        """Ask for the state. Says whether the twin still runs."""
        return self._ask(READ)

    @property
    def time(self) -> float:
        return float(self._last[0])

    def pose(self) -> np.ndarray:
        return self._last[2:].copy()

    @property
    def harness(self) -> bool:
        return bool(self._last[1])

    @harness.setter
    def harness(self, on: bool) -> None:
        self._ask(HARNESS_ON if on else HARNESS_OFF)

    def close(self) -> None:
        with contextlib.suppress(BrokenPipeError):
            self._relay.stdin.close()
        try:
            self._relay.wait(CLOSE_TIMEOUT)
        except subprocess.TimeoutExpired:
            self._relay.kill()
        self._relay.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _ask(self, request: bytes) -> bool:
        try:
            self._relay.stdin.write(request)
            self._relay.stdin.flush()
        except BrokenPipeError:
            return False
        answer = self._relay.stdout.read(8 * self._size)
        if len(answer) < 8 * self._size:
            return False
        self._last = np.frombuffer(answer, dtype=np.float64)
        return True
