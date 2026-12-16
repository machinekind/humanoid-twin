"""Walk the robot through the whole chain, apart from any running twin.

The twin and the robot computer share a network namespace of their own, with
their own CAN buses, and the robot computer has no gamepad. A script in it
presses X, A and B on /joy. Then the harness comes off and the robot walks
forward at half speed. The run needs root for the namespace and saves frames
of the walk in .cache/walk/.
"""

import contextlib
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING

import click
import mujoco
import numpy as np
from PIL import Image

from humanoid_twin import paths
from humanoid_twin.cli import runtime_option
from humanoid_twin.description import model as body_model
from humanoid_twin.robot_computer import docker
from humanoid_twin.robot_computer.computer import RobotComputer
from humanoid_twin.robot_computer.runtime import RUNTIMES
from humanoid_twin.robot_computer.software import RobotSoftware
from humanoid_twin.session import Session

if TYPE_CHECKING:
    from humanoid_twin.robot_computer.runtime import Runtime
    from humanoid_twin.session import SharedState

CLI = Path(sys.executable).with_name("humanoid-twin")
JOY = Path(__file__).with_name("joy.py")
OUTPUT = paths.CACHE / "walk"
WALK = 3.0  # seconds; longer walks can hit the ankle limit
X, A, B = 2, 0, 1


@contextlib.contextmanager
def network(image: str) -> tuple[str, str]:
    """A container that only holds a network namespace, and its process."""
    started = docker.run("run", "-d", "--network", "none", "--entrypoint", "sleep", image, "inf")
    if started.returncode != 0:
        raise RuntimeError(started.stderr)
    container = started.stdout.strip()
    try:
        inspected = docker.run("inspect", "-f", "{{.State.Pid}}", container)
        inspected.check_returncode()
        yield container, inspected.stdout.strip()
    finally:
        docker.run("rm", "-f", container)


def in_network(process: str, root: Path, *command: str, as_user: bool = True) -> list[str]:
    user = ["setpriv", f"--reuid={os.getuid()}", f"--regid={os.getgid()}", "--init-groups"] if as_user else []
    return ["sudo", "nsenter", "-t", process, "-n", *user, "env", f"PIXI_PROJECT_ROOT={root}", *command]


def wait_for(condition, timeout: float = 30.0) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            raise TimeoutError
        time.sleep(0.2)


class Recorder:
    """Samples the time and positions of the body at 50 Hz."""

    def __init__(self, state: SharedState):
        self._state = state
        self.rows = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._record)
        self._thread.start()

    def _record(self) -> None:
        while not self._stop.wait(0.02):
            self.rows.append([self._state.time, *self._state.pose()])

    def stop(self) -> np.ndarray:
        self._stop.set()
        self._thread.join()
        return np.array(self.rows)


def press(computer: RobotComputer, *steps: str) -> None:
    script = 'source "/opt/ros/${ROS_DISTRO}/setup.bash" && python3 /tmp/joy.py "$@"'
    subprocess.run(computer.exec("bash", "-c", script, "joy", *steps), check=True)


def walk(root: Path, container: str, process: str, runtime: Runtime) -> tuple[np.ndarray, float, list[str]]:
    """The recorded positions, the time the walk started and the log of the robot software."""
    session = Session(root / ".cache")
    subprocess.run(in_network(process, root, str(CLI), "can", "up", as_user=False), check=True, capture_output=True)
    twin = subprocess.Popen(in_network(process, root, str(CLI), "run"), stdout=subprocess.DEVNULL)
    computer = RobotComputer(
        f"humanoid-twin-walk-{container[:12]}",
        network=f"container:{container}",
        gamepad=False,
        heartbeat=root / ".cache/robot-computer/alive",
        runtime=runtime,
    )
    log: list[str] = []
    try:
        wait_for(session.state_file.exists)
        computer.switch_on(session.imu_link.resolve())
        docker.run("cp", str(JOY), f"{computer.name}:/tmp/joy.py").check_returncode()
        software = RobotSoftware(computer, "default", gamepad=False)
        # A restart would hide a failure of the runtime under test.
        worker = threading.Thread(target=software.run_once, args=(log.append,), daemon=True)
        worker.start()
        wait_for(lambda: not worker.is_alive() or any("Press 'X'" in line for line in log), timeout=60.0)
        if not worker.is_alive():
            raise click.ClickException("Robot software exited during startup\n" + "\n".join(log[-20:]))
        state = session.attach(body_model.load())
        recorder = Recorder(state)
        try:
            press(computer, f"press:{X}:3", f"press:{A}:6", f"press:{B}:3")
            state.harness = False
            press(computer, "stick:0:2")
            start = state.time
            press(computer, f"stick:0.5:{WALK}", "stick:0:1")
        finally:
            rows = recorder.stop()
        if not worker.is_alive():
            raise click.ClickException("Robot software exited during the walk\n" + "\n".join(log[-20:]))
        return rows, start, log.copy()
    finally:
        computer.switch_off()
        twin.terminate()
        twin.wait()


def render(model: mujoco.MjModel, rows: np.ndarray, times: np.ndarray, path: Path) -> None:
    data = mujoco.MjData(model)
    renderer = mujoco.Renderer(model, 360, 480)
    camera = mujoco.MjvCamera()
    camera.distance, camera.azimuth, camera.elevation = 1.4, 60.0, -8.0
    frames = []
    for t in times:
        data.qpos[:] = rows[np.searchsorted(rows[:, 0], t), 1:]
        mujoco.mj_forward(model, data)
        camera.lookat[:] = [data.qpos[0], data.qpos[1], 0.3]
        renderer.update_scene(data, camera)
        frames.append(renderer.render())
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.vstack([np.hstack(frames[:5]), np.hstack(frames[5:])])).save(path)


def foot_lift(model: mujoco.MjModel, rows: np.ndarray) -> float:
    """The smaller of the heights the two feet rise to, in metres."""
    data = mujoco.MjData(model)
    feet = [model.body(f"{side}_ankle_roll_link").id for side in ("left", "right")]
    heights = []
    for row in rows:
        data.qpos[:] = row[1:]
        mujoco.mj_kinematics(model, data)
        heights.append(data.xpos[feet, 2])
    heights = np.array(heights)
    return float((heights.max(axis=0) - heights.min(axis=0)).min())


@click.command()
@runtime_option
def main(runtime: str) -> None:
    """Run the automated walk with the selected robot software."""
    selected = RUNTIMES[runtime]
    output = OUTPUT if runtime == "upstream" else OUTPUT / runtime
    print(f"runtime: {runtime} ({selected.image})", flush=True)
    try:
        selected.prepare()
    except subprocess.CalledProcessError as e:
        raise click.ClickException(f"could not build {selected.image}") from e
    with tempfile.TemporaryDirectory() as directory, network(selected.image) as (container, process):
        root = Path(directory)
        (root / ".cache").mkdir()
        (root / ".cache/roboto_origin").symlink_to(paths.ROBOTO_ORIGIN)
        rows, start, log = walk(root, container, process, selected)
    model = body_model.load()
    walking = rows[rows[:, 0] >= start]
    render(model, rows, np.linspace(start + 1.0, start + 2.0, 10), output / "walk.png")
    checks = {
        "the policy started": any("Inference started" in line for line in log),
        "no joint left its limits": not any("out of limit" in line for line in log),
        "the robot walked forward 0.3 m": walking[-1, 1] - walking[0, 1] > 0.3,
        "the robot is upright": walking[:, 3].min() > 0.6,
        "both feet lifted 2 cm": foot_lift(model, walking) > 0.02,
    }
    for check, passed in checks.items():
        print(f"{'pass' if passed else 'FAIL'}  {check}")
    print(f"frames of the walk: {output / 'walk.png'}")
    if not all(checks.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
