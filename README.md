# humanoid-twin

A virtual twin of [Czesio](https://github.com/machinekind/humanoid), a
humanoid based on Roboto Origin. The robot software, `roboparty_deploy`, runs
unchanged against a MuJoCo simulation of the
[`rpo.xml`](docs/robot-model.md) model, so a policy goes through the same
drivers, gamepad and safety checks as on the robot. The twin puts Linux
devices in place of the robot hardware:

| On the robot | In the twin |
| --- | --- |
| RDK X5, the robot computer | The [Roboto Origin Runtime](https://github.com/AntonVynohradov/Roboto-Origin-Runtime) container |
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

## Licence

[MIT](LICENSE).
