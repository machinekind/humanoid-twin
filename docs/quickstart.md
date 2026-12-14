# Quickstart

These steps start the twin and make the robot walk. They follow the start-up
of the real robot and say where the twin differs. First install the tools
listed in the [README](../README.md#run).

## Prepare the machine

On the robot, the motors connect to the computer through the four CAN channels
of the `RBE_Board`. In the twin, four virtual CAN interfaces, `can0` to
`can3`, take their place. The pad, which stands in for the gamepad, needs
write access to `/dev/uinput`. Both last until the next reboot:

```bash
pixi run can-up
sudo chown $USER /dev/uinput
```

On macOS, `pixi run can-up` also starts the Linux VM, which already grants the
write access, so the second command is not needed.

## Start the four programs

Each in its own terminal, in this order:

| Command | Role |
| --- | --- |
| `pixi run twin` | The robot hardware. It reports changes such as the motors switching on. |
| `pixi run robot` | The robot software, in a container in place of the RDK X5. The first start builds the image, which takes a while. Wait for `ready`. |
| `pixi run view` | The view of the robot. |
| `pixi run pad` | The gamepad: keys held in this terminal act as its buttons and stick. |

## Stand the robot up

As on the stand, the robot hangs in a harness, but the view does not show it.
Press the gamepad buttons as keys in the pad terminal:

| Key | Effect | Then wait for |
| --- | --- | --- |
| X | Motors on. | `twin` reporting the motors enabled. |
| A | Default pose. | The robot to stop moving. |
| B | Policy on. | `robot` showing `Inference started`. |

## Walk

Instead of lowering the robot from the stand, press H to take off the
harness. The arrows act as the stick, with Shift for full speed, Q and E turn,
and B pauses the policy.

The walk is not stable yet: after a few seconds an ankle can reach its limit
and the robot falls.

## After a fall

The robot software stops with `FATAL: Joint … out of limit!` and `robot`
starts it again. Instead of lifting the robot back onto the stand, restart
`twin`, then `robot`.

## Stop

Ctrl+C in each terminal, or `pixi run stop`. `pixi run can-down` removes the
CAN interfaces.

## Without a desktop

`pixi run walk` takes the same steps by itself, apart from a running twin,
and saves frames to `.cache/walk/walk.png`.
