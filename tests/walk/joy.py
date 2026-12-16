"""Publish /joy in the robot computer: press buttons and push the right stick.

Each argument is press:<button>:<seconds after> or stick:<forward>:<seconds>,
with the button numbers and the stick of the Linux joystick interface.
"""

import sys
import time

import rclpy
from sensor_msgs.msg import Joy

RELEASED_TRIGGER = 1.0  # joy_node reports a released trigger as 1


def publish(seconds: float, button: int | None = None, forward: float = 0.0) -> None:
    end = time.time() + seconds
    while time.time() < end:
        message = Joy()
        message.axes = [0.0, 0.0, RELEASED_TRIGGER, 0.0, forward, RELEASED_TRIGGER, 0.0, 0.0]
        message.buttons = [int(i == button) for i in range(11)]
        publisher.publish(message)
        time.sleep(0.02)


rclpy.init()
node = rclpy.create_node("walk")
publisher = node.create_publisher(Joy, "/joy", 10)
# The first press lasts only 200 ms. Wait for discovery before starting it.
deadline = time.monotonic() + 10
while publisher.get_subscription_count() == 0:
    if time.monotonic() >= deadline:
        sys.exit("No subscriber discovered on /joy")
    rclpy.spin_once(node, timeout_sec=0.05)

for step in sys.argv[1:]:
    kind, value, seconds = step.split(":")
    if kind == "press":
        publish(0.2, button=int(value))
        publish(float(seconds))
    else:
        publish(float(seconds), forward=float(value))
