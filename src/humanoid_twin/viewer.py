"""A viewer of the running twin, in a process of its own."""

import sys
import threading
import time
from typing import TYPE_CHECKING

import glfw
import mujoco
import mujoco.viewer

from humanoid_twin.description.model import BASE_BODY, HARNESS

if TYPE_CHECKING:
    from collections.abc import Callable

    from humanoid_twin.relay import RemoteState
    from humanoid_twin.session import SharedState

PERIOD = 1 / 60
# The camera follows the base and looks at the robot from the front and its left side.
CAMERA_DISTANCE = 2.5
CAMERA_AZIMUTH = 225.0
CAMERA_ELEVATION = -20.0
CLOSE_TIMEOUT = 5.0


def watch(model: mujoco.MjModel, state: SharedState | RemoteState, twin_running: Callable[[], bool]) -> None:
    """Show the shared state until the window closes or the twin stops.

    The window opens with the scene alone. Tab and Shift+Tab show the side
    panels. Toggling the harness in the Equality section of the right panel
    toggles it in the twin. It asks twin_running once per frame, before it
    reads the state.
    """
    # On Wayland, GLFW otherwise loads the system libdecor, whose GTK plugin
    # fails against the libraries of the Pixi environment.
    glfw.init_hint(glfw.WAYLAND_LIBDECOR, glfw.WAYLAND_DISABLE_LIBDECOR)
    data = mujoco.MjData(model)
    harness = model.equality(HARNESS).id
    shown = state.harness
    before = set(threading.enumerate())
    with mujoco.viewer.launch_passive(model, data, show_left_ui=False, show_right_ui=False) as window:
        with window.lock():
            _follow_base(window.cam, model)
        while window.is_running() and twin_running():
            with window.lock():
                if data.eq_active[harness] != shown:
                    state.harness = bool(data.eq_active[harness])
                shown = state.harness
                data.eq_active[harness] = shown
                data.qpos[:] = state.pose()
                data.time = state.time
                mujoco.mj_forward(model, data)
            window.sync()
            time.sleep(PERIOD)
    # The viewer renders in a daemon thread, which close() only asks to stop.
    # Exiting the interpreter while it still renders crashes the process. On
    # macOS, mjpython renders on the main thread instead, which shows here only
    # as a dummy thread that cannot be joined.
    if sys.platform != "darwin":
        for thread in set(threading.enumerate()) - before:
            thread.join(CLOSE_TIMEOUT)


def _follow_base(camera: mujoco.MjvCamera, model: mujoco.MjModel) -> None:
    camera.type = mujoco.mjtCamera.mjCAMERA_TRACKING
    camera.trackbodyid = model.body(BASE_BODY).id
    camera.distance = CAMERA_DISTANCE
    camera.azimuth = CAMERA_AZIMUTH
    camera.elevation = CAMERA_ELEVATION
