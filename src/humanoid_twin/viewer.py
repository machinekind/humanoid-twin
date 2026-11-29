"""A viewer of the running twin, in a process of its own."""

import threading
import time
from collections.abc import Callable

import glfw
import mujoco
import mujoco.viewer
import numpy as np

from humanoid_twin.description.model import BASE_BODY
from humanoid_twin.session import SharedState

PERIOD = 1 / 60
# The camera follows the base and looks at the robot from the front and its left side.
CAMERA_DISTANCE = 2.5
CAMERA_AZIMUTH = 225.0
CAMERA_ELEVATION = -20.0
CLOSE_TIMEOUT = 5.0


def watch(model: mujoco.MjModel, state: SharedState, twin_running: Callable[[], bool]) -> None:
    """Show the shared state until the window closes or the twin stops.

    The window opens with the scene alone. Tab and Shift+Tab show the side
    panels. Toggling an equality constraint, such as the harness, in the
    Equality section of the right panel toggles it in the twin.
    """
    # On Wayland, GLFW otherwise loads the system libdecor, whose GTK plugin
    # fails against the libraries of the Pixi environment.
    glfw.init_hint(glfw.WAYLAND_LIBDECOR, glfw.WAYLAND_DISABLE_LIBDECOR)
    data = mujoco.MjData(model)
    shown = state.eq_active.copy()
    before = set(threading.enumerate())
    with mujoco.viewer.launch_passive(model, data, show_left_ui=False, show_right_ui=False) as window:
        with window.lock():
            window.cam.type = mujoco.mjtCamera.mjCAMERA_TRACKING
            window.cam.trackbodyid = model.body(BASE_BODY).id
            window.cam.distance = CAMERA_DISTANCE
            window.cam.azimuth = CAMERA_AZIMUTH
            window.cam.elevation = CAMERA_ELEVATION
        while window.is_running() and twin_running():
            with window.lock():
                if not np.array_equal(data.eq_active, shown):
                    state.eq_active[:] = data.eq_active
                shown = state.eq_active.copy()
                data.eq_active[:] = shown
                data.qpos[:] = state.qpos
                data.time = state.time[0]
                mujoco.mj_forward(model, data)
            window.sync()
            time.sleep(PERIOD)
    # The viewer renders in a daemon thread, which close() only asks to stop.
    # Exiting the interpreter while it still renders crashes the process.
    for thread in set(threading.enumerate()) - before:
        thread.join(CLOSE_TIMEOUT)
