"""Changes in the emulated hardware, reported once each."""

from collections import Counter
from typing import TYPE_CHECKING

from humanoid_twin.simulation.loop import Periodic

if TYPE_CHECKING:
    from collections.abc import Callable

    from humanoid_twin.devices.damiao.bus import MotorBus
    from humanoid_twin.devices.damiao.motor import Motor
    from humanoid_twin.simulation.body import Body

PERIOD = 0.2


class HardwareEvents:
    """The device that reports the robot computer, the motors, their MIT
    commands and the harness.

    A change is reported once it has lasted a whole PERIOD, so that the
    motors that the robot software enables one by one give a single line.
    """

    def __init__(
        self,
        echo: Callable[[str], None],
        body: Body,
        motors: list[Motor],
        bus: MotorBus,
        computer_on: Callable[[], bool],
    ):
        self._echo = echo
        self._body = body
        self._motors = motors
        self._bus = bus
        self._computer_on = computer_on
        self._periodic = Periodic(PERIOD)
        self._commands = 0
        self._seen: dict[str, str] = {}
        self._reported: dict[str, str] = {}

    def update(self, time: float) -> None:
        if not self._periodic.due(time):
            return
        commands = self._bus.commands
        observed = self._observe(receiving_commands=commands > self._commands)
        self._commands = commands
        for name, now in observed.items():
            if self._seen.get(name) == now and self._reported.get(name) != now:
                self._reported[name] = now
                self._echo(f"{time:8.1f} s  {now}")
            self._seen[name] = now

    def _observe(self, receiving_commands: bool) -> dict[str, str]:
        return {
            "computer": "robot computer on" if self._computer_on() else "robot computer off",
            "motors": f"motors: {self._motor_states()}",
            "commands": "receiving MIT commands" if receiving_commands else "no MIT commands",
            "harness": "harness on" if self._body.harness else "harness off",
        }

    def _motor_states(self) -> str:
        counts = Counter(m.state.name.lower() for m in self._motors)
        return ", ".join(f"{n} {state}" for state, n in counts.most_common())
