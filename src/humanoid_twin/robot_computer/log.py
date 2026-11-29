"""The events in the log of the robot software worth showing.

The log is reduced to the events of the nodes and the drivers, without the
parameter dump and the button help that inference_node prints at start.
"""

import re

_NODE = re.compile(r"\[(INFO|WARN|ERROR|FATAL)\] \[[\d.]+\] \[(inference_node|main|joy_node)\]: (.*)")
_DRIVER = re.compile(r"\[(motors|imu)\] \[(warning|error|critical)\] (.*)")
_DIED = re.compile(r"\[ERROR\] \[[\w.-]+\]: process has died")
# The parameter dump and the button help that inference_node prints at start.
_SETUP = re.compile(r"^([A-Za-z_0-9 ]+: |Press '|Right Stick|LT/RT)")


def event(line: str) -> str | None:
    """The part of a log line worth showing, or None."""
    if match := _NODE.search(line):
        level, node, message = match.groups()
        if message.startswith("Press 'X'"):
            return "ready"
        if level == "INFO":
            return None if node == "inference_node" and _SETUP.match(message) else message
        return f"{level}: {message}"
    if match := _DRIVER.search(line):
        source, level, message = match.groups()
        return f"{level.upper()}: {source}: {message}"
    if _DIED.search(line):
        return "ERROR: inference_node exited"
    return None
