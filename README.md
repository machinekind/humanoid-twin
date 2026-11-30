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

The twin needs Linux with the `vcan` kernel module, Docker and `sudo`. Pixi
installs everything else. The pad needs a terminal that reports key releases
through the kitty keyboard protocol, such as foot, kitty, Ghostty or
Alacritty.

```bash
pixi run can-up
sudo chown $USER /dev/uinput
pixi run twin
pixi run robot
pixi run view
pixi run pad
```

`can-up` asks for `sudo` and creates the virtual CAN buses `can0` to `can3`,
which the robot software and the twin share. It refuses to touch interfaces
that already exist. `pixi run can-down` removes the buses, and so does a
reboot. `chown` gives the pad write access to `/dev/uinput` until the next
reboot.

`twin`, `robot`, `view` and `pad` each run in their own terminal until Ctrl+C.
`twin` simulates the robot hardware. `robot` runs the robot software on the
robot computer, the
[Roboto Origin Runtime](https://github.com/AntonVynohradov/Roboto-Origin-Runtime)
container. Its first start builds the container image. `view` shows the twin.
`pad` turns keys held in its terminal into a gamepad and lists the keys.
`pixi run stop` stops the twin and the robot computer.

## Licence

[MIT](LICENSE).
