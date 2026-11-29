"""Changes in the emulated hardware, reported once each."""

from collections import Counter
from collections.abc import Callable

PERIOD = 0.2


class Events:
    """Watches the robot computer, the motors, their MIT commands and the harness.

    check(), called every PERIOD of simulation time, reports a change only
    once it has lasted a whole period, so that the motors that the robot
    software enables one by one give a single line.
    """

    def __init__(self, twin, link, echo: Callable[[str], None], computer_on: Callable[[], bool]):
        self._twin = twin
        self._link = link
        self._echo = echo
        self._computer_on = computer_on
        self._seen: dict[str, str] = {}
        self._reported: dict[str, str] = {}
        self._commands = 0

    def _motors(self) -> str:
        counts = Counter(m.state.name.lower().replace("_", " ") for m in self._twin.motors)
        return ", ".join(f"{n} {state}" for state, n in sorted(counts.items(), key=lambda kv: -kv[1]))

    def _receiving(self) -> str:
        commands = sum(responder.commands for _, responder in self._link.responders.values())
        receiving = commands > self._commands
        self._commands = commands
        return "receiving MIT commands" if receiving else "no MIT commands"

    def _harness(self) -> str:
        return "harness on" if self._twin.data.eq_active[0] else "harness off"

    def check(self) -> None:
        computer = "robot computer on" if self._computer_on() else "robot computer off"
        for name, now in (
            ("computer", computer),
            ("motors", f"motors: {self._motors()}"),
            ("commands", self._receiving()),
            ("harness", self._harness()),
        ):
            if self._seen.get(name) == now and self._reported.get(name) != now:
                self._reported[name] = now
                self._echo(f"{self._twin.data.time:8.1f} s  {now}")
            self._seen[name] = now
