"""The twin in real time, with the devices that connect it to the outside."""

import time
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from humanoid_twin.simulation.twin import Twin

# The simulation clock restarts from the wall clock when it falls further
# behind, for example after a slow step.
MAX_LAG = 0.1


# Lets a time that falls on the end of a period start the next one despite
# rounding.
ROUNDING = 1e-9


class Device(Protocol):
    def update(self, time: float) -> None:
        """Exchange data with the outside before the time step at time."""
        ...


class Periodic:
    """Says when a device that works at a lower rate than the simulation is due."""

    def __init__(self, period: float):
        self._period = period
        self._tick = -1

    def due(self, time: float) -> bool:
        tick = int(time / self._period + ROUNDING)
        if tick == self._tick:
            return False
        self._tick = tick
        return True


class RealTimeLoop:
    def __init__(self, twin: Twin, devices: list[Device]):
        self._twin = twin
        self._devices = devices
        self._stopping = False

    def stop(self) -> None:
        """End run(). Safe to call from a signal handler."""
        self._stopping = True

    def run(self) -> None:
        twin = self._twin
        start = time.perf_counter() - twin.time
        while not self._stopping:
            now = time.perf_counter() - start
            if now - twin.time > MAX_LAG:
                start = time.perf_counter() - twin.time
                now = twin.time
            while twin.time < now:
                for device in self._devices:
                    device.update(twin.time)
                twin.step()
            time.sleep(max(0.0, twin.time - (time.perf_counter() - start)))
