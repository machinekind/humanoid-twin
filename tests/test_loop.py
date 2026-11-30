import time

import pytest

from humanoid_twin.simulation.loop import Periodic, RealTimeLoop

STEP = 0.002


class FakeTwin:
    def __init__(self):
        self.time = 0.0

    def step(self):
        self.time += STEP


class StopAfter:
    """A device that records the times it is updated at and stops the loop after some."""

    def __init__(self, updates: int):
        self.times = []
        self._updates = updates
        self.loop = None

    def update(self, time: float) -> None:
        self.times.append(time)
        if len(self.times) == self._updates:
            self.loop.stop()


def test_periodic_is_due_once_per_period_in_steps_that_fill_it():
    periodic = Periodic(5 * STEP)
    due = [periodic.due(n * STEP) for n in range(500)]
    assert sum(due) == 100
    assert due[:6] == [True, False, False, False, False, True]


def test_devices_get_the_time_of_every_step_before_it():
    twin = FakeTwin()
    device = StopAfter(10)
    device.loop = RealTimeLoop(twin, [device])
    device.loop.run()
    steps = len(device.times)
    assert steps >= 10
    assert device.times == pytest.approx([n * STEP for n in range(steps)])
    assert twin.time == pytest.approx(steps * STEP)


def test_the_loop_keeps_to_real_time():
    device = StopAfter(50)
    device.loop = RealTimeLoop(FakeTwin(), [device])
    start = time.perf_counter()
    device.loop.run()
    assert time.perf_counter() - start == pytest.approx(49 * STEP, abs=0.03)
