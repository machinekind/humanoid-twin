# humanoid-twin

A virtual twin of [Czesio](https://github.com/machinekind/humanoid), a
humanoid based on Roboto Origin. The selected robot software runs
unchanged against a MuJoCo simulation of the
[`rpo.xml`](docs/robot-model.md) model, so a policy goes through the same
drivers, gamepad and safety checks as on the robot. The twin puts Linux
devices in place of the robot hardware:

| On the robot | In the twin |
| --- | --- |
| RDK X5, the robot computer | A container with the [selected runtime](#choose-the-robot-software) |
| The four CAN channels of the `RBE_Board`, one per limb, with the Damiao motors | Virtual CAN interfaces `can0` to `can3`, on which the twin answers for the motors |
| HiPNUC IMU on USB | A pseudo-terminal in place of its serial port |
| Gamepad receiver | A virtual gamepad, driven by keys held in a terminal |

## Run

The twin needs Linux with the `vcan` kernel module, [Pixi](https://pixi.sh),
Docker and `sudo`. Pixi installs everything else. The pad needs a terminal that
reports key releases, such as foot, kitty, Ghostty or Alacritty.

```bash
pixi run can-up
sudo chown $USER /dev/uinput
pixi run twin
pixi run robot
pixi run view
pixi run pad
```

The first two commands prepare the machine until the next reboot: the CAN
interfaces and write access for the virtual gamepad. The other four each run in
a terminal of their own until Ctrl+C. [Quickstart](docs/quickstart.md) takes
the robot through a first walk.

## Choose the robot software

Use `--runtime` with `robot` or `walk`. Both default to `upstream`.

| Runtime | Software | ROS 2 | Middleware |
| --- | --- | --- | --- |
| `upstream` | [Roboto Origin Runtime](https://github.com/AntonVynohradov/Roboto-Origin-Runtime) with `roboparty_deploy` from `main` at image build time | Humble | Cyclone DDS |
| `dds` | [humanoid-inference before migration](https://github.com/machinekind/humanoid-inference/commit/49c7872c9dbb61de4b54799569d3e91d5022f4a4) | Jazzy | Cyclone DDS |
| `zenoh` | [humanoid-inference with Zenoh](https://github.com/machinekind/humanoid-inference/commit/beeffb757206b4afab7a9bb9d62bcbe96827e700) | Jazzy | Zenoh |

For an interactive run, use `pixi run robot --runtime zenoh` in the robot
terminal. Stop it with Ctrl+C before switching runtimes. Zenoh starts its
own router on `127.0.0.1:7447`.

To compare the two Jazzy builds, run the same walk with each one. They
share the RPO policy, motor and IMU drivers, and CPU assignments (1–3).

```bash
pixi run walk --runtime dds
pixi run walk --runtime zenoh
```

The frames go to `.cache/walk/dds/walk.png` and `.cache/walk/zenoh/walk.png`.
The [runtime definitions](src/humanoid_twin/robot_computer/runtime.py) pin
the inference revisions. Change a revision there to test a different commit.

## Licence

[MIT](LICENSE).
