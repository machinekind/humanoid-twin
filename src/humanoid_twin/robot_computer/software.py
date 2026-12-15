"""The robot software: joy_node and inference_node of roboparty_deploy on the
robot computer.

It runs in a process group of its own until inference_node ends, for example
after a safety stop.
"""

import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

    from humanoid_twin.robot_computer.computer import RobotComputer

SCRIPT = Path(__file__).with_name("robot-software.sh")
PID_FILE = "/tmp/robot-software.pid"  # the process group of the running software, in the container


class RobotSoftware:
    def __init__(self, computer: RobotComputer, policy: str, gamepad: bool = True):
        self._computer = computer
        self._policy = policy
        self._gamepad = gamepad
        self._process: subprocess.Popen | None = None

    def running(self) -> bool:
        check = f"kill -0 $(cat {PID_FILE}) 2>/dev/null"
        return (
            subprocess.run(self._computer.exec("bash", "-c", check), capture_output=True, check=False).returncode == 0
        )

    def supervise(self, on_line: Callable[[str], None], on_restart: Callable[[], None]) -> None:
        """Run the software and start it again whenever it ends, until the
        robot computer is switched off. Passes on every line of its log."""
        while True:
            self.run_once(on_line)
            if not self._computer.container_running():
                return
            on_restart()

    def stop(self) -> None:
        stop = f"kill -INT -- -$(cat {PID_FILE}) 2>/dev/null"
        subprocess.run(self._computer.exec("bash", "-c", stop), capture_output=True, check=False)
        if self._process is not None:
            self._process.wait()

    def run_once(self, on_line: Callable[[str], None]) -> None:
        """Run one instance and forward its log until it exits."""
        gamepad = "gamepad" if self._gamepad else "no-gamepad"
        self._process = subprocess.Popen(
            self._computer.exec(
                "setsid", "--wait", "bash", "-c", SCRIPT.read_text(), SCRIPT.name, self._policy, gamepad, PID_FILE
            ),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        for line in self._process.stdout:
            on_line(line.rstrip())
        self._process.wait()
