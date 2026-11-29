import pytest

from humanoid_twin.robot import event

LOG = {
    "[python3-1] [INFO] [1795970579.278434801] [inference_node]: Motors initialized": "Motors initialized",
    "[python3-1] [INFO] [1795970535.317306090] [inference_node]: dt: 0.004000": None,
    "[python3-1] [INFO] [1795970535.317258430] [inference_node]: policy 0: policy.onnx": None,
    "[python3-1] [INFO] [1795970559.805020000] [inference_node]: Press 'X' to initialize/deinitialize motors": "ready",
    "[python3-1] [INFO] [1795970559.805042306] [inference_node]: Press 'A' to reset motors": None,
    "[python3-1] [FATAL] [1795970627.542208462] [inference_node]: Joint 5 out of limit! Shutting down...":
        "FATAL: Joint 5 out of limit! Shutting down...",
    "[python3-1] [2026-11-29 16:42:15.317] [imu] [error] Failed to open serial port: /dev/ttyUSB0":
        "ERROR: imu: Failed to open serial port: /dev/ttyUSB0",
    "[python3-1] [2026-11-29 16:43:47.763] [motors] [info] CAN interface can1 closed successfully.": None,
    "[ERROR] [python3-1]: process has died [pid 70, exit code 1, cmd '/usr/bin/python3 ...": "ERROR: inference_node exited",
    "[INFO] [1795972590.1] [joy_node]: Opened joystick: humanoid-twin pad.  deadzone: 0.050000":
        "Opened joystick: humanoid-twin pad.  deadzone: 0.050000",
    "-- can0: state UNKNOWN": None,
    "[INFO] [launch]: Default logging verbosity is set to INFO": None,
}


@pytest.mark.parametrize("line, shown", LOG.items())
def test_event(line, shown):
    assert event(line) == shown
