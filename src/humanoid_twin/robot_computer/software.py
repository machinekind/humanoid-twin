"""The robot software: joy_node and inference_node of roboparty_deploy on the
robot computer.

It runs in a process group of its own until inference_node ends, for example
after a safety stop.
"""

import subprocess
from collections.abc import Callable

from humanoid_twin.robot_computer.computer import RobotComputer

SESSION = "/tmp/robot-software.pid"  # the process group of the running software, in the container


class RobotSoftware:
    def __init__(self, computer: RobotComputer, policy: str, gamepad: bool = True):
        self._computer = computer
        self._policy = policy
        self._gamepad = gamepad
        self._process: subprocess.Popen | None = None

    def running(self) -> bool:
        check = f"kill -0 $(cat {SESSION}) 2>/dev/null"
        return subprocess.run(self._computer.exec("bash", "-c", check), capture_output=True).returncode == 0

    def supervise(self, on_line: Callable[[str], None], on_restart: Callable[[], None]) -> None:
        """Run the software and start it again whenever it ends, until the
        robot computer is switched off. Passes on every line of its log."""
        while True:
            self._run(on_line)
            if not self._computer.running():
                return
            on_restart()

    def stop(self) -> None:
        stop = f"kill -INT -- -$(cat {SESSION}) 2>/dev/null"
        subprocess.run(self._computer.exec("bash", "-c", stop), capture_output=True)
        if self._process is not None:
            self._process.wait()

    def _run(self, on_line: Callable[[str], None]) -> None:
        self._process = subprocess.Popen(
            self._computer.exec("setsid", "--wait", "bash", "-c", self._script()),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        for line in self._process.stdout:
            on_line(line.rstrip())
        self._process.wait()

    def _script(self) -> str:
        joy = "ros2 run joy joy_node & " if self._gamepad else ""
        return (
            "source /opt/ros/humble/setup.bash && source /opt/roboto_ws/install/setup.bash"
            f" && cd /opt/roboto_ws && echo $$ > {SESSION}"
            f" && {{ {joy}ros2 launch roboparty_inference inference.launch.py robot:=rpo policy:={self._policy};"
            f" kill $(jobs -p) 2>/dev/null; wait; rm -f {SESSION}; }}"
        )
