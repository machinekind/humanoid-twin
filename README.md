# humanoid-twin

A virtual twin of [Czesio](https://github.com/machinekind/humanoid), a
humanoid based on Roboto Origin. The robot software, `roboparty_deploy`, runs
unchanged against a MuJoCo simulation. The twin emulates the Damiao motors on
virtual CAN buses and the IMU on a pseudo-terminal. A policy is then tested
through the same drivers, threads, gamepad and safety checks as on the robot.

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

The robot model is RoboParty's `rpo.xml`, from the
[`roboto_origin`](https://github.com/Roboparty/roboto_origin) revision that
[Czesio](https://github.com/machinekind/humanoid) pins.

## Licence

[MIT](LICENSE).
