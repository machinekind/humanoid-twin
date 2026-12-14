# Architecture

The twin replaces the hardware of the robot, not its software. Its processes
run side by side and meet only at Linux interfaces. The robot software uses
the same interfaces on the robot, so it runs unchanged:

```mermaid
flowchart LR
    pad -- "gamepad (uinput)" --> computer["robot computer"]
    computer -- "MIT commands (can0–can3)" --> twin
    twin -- "motor states (can0–can3)" --> computer
    twin -- "IMU (pseudo-terminal)" --> computer
    twin -- "body (shared state file)" --> view
    view -- "harness" --> twin
    pad -- "harness" --> twin
```

## On macOS

The interfaces exist only on Linux, so on macOS the twin, the robot computer
and the pad run in a Linux VM of [Lima](https://lima-vm.io), which
`scripts/vm.yaml` describes. The VM mounts the project directory at the same
path, and the pixi tasks of the Mac run the tasks of the same name in it
through `scripts/vm.sh`. The pad reads the keys of the Mac terminal through
that command.

Only the view runs on the Mac, so that its window opens there. It cannot map
the shared state file across the VM, so it starts `humanoid-twin relay` in the
VM and exchanges the state with it through the standard streams of that
command, once per frame.

## Find the code

| Package | What it holds |
| --- | --- |
| `description` | What RoboParty publishes about the robot: `rpo.xml` with the harness, the motors of `robot.yaml` and the ankle linkage. |
| `simulation` | The body in MuJoCo, the conversion between motors and joints, and the real-time loop. |
| `devices` | The hardware the robot software talks to: the Damiao motors on CAN, the HiPNUC IMU and the vcan buses. |
| `events.py` | The changes in the hardware that `run` reports. |
| `robot_computer` | The Roboto Origin Runtime container and the robot software on it. |
| `pad` | The gamepad driven by keys held in the terminal. |
| `session.py` | The files through which the processes of a running twin find each other. |
| `relay.py` | The shared state of a twin in the VM on macOS, passed to the view on the Mac. |
| `viewer.py` | The window of `view`. |
| `programs` | The programs of the commands, each assembled from the parts it needs. |
| `cli.py` | The commands, which run the programs and show why one refuses to run. |

Each package depends only on the ones above it in the table and on
`paths.py`, which says where the files are.

## Add a device

A device exchanges data with the outside once per time step, through
`update(time)`. In each step the loop first updates every device. Then the
motors turn the angles they report into torques by the MIT law, and the body
takes the joint torques for one step. A new device implements `update` and
joins the list in `programs/twin.py`. It keeps its own rate with `Periodic`,
as the IMU does.

## Check a change

`pixi run lint` checks the formatting and lints the Python code and the shell
scripts. `pixi run test` runs the unit tests in a second or two, then the
`roboparty_deploy` drivers against the emulated motor and IMU. `pixi run walk`
runs the whole chain in a network namespace of its own, apart from a running
twin. It presses the buttons, walks the robot and saves frames of the walk.
