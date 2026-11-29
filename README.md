# humanoid-twin

A virtual twin of [Czesio](https://github.com/machinekind/humanoid), a
humanoid based on Roboto Origin. The robot software, `roboparty_deploy`, runs
unchanged against a MuJoCo simulation. The twin emulates the Damiao motors on
virtual CAN buses and the IMU on a pseudo-terminal. A policy is then tested
through the same drivers, threads, gamepad and safety checks as on the robot.

## Run

The twin needs Linux with the `vcan` kernel module, Docker and `sudo`. Pixi
installs everything else.

```bash
pixi run can-up
pixi run twin
pixi run robot
pixi run view
pixi run pad
```

`can-up` asks for `sudo` and creates the virtual CAN buses `can0` to `can3`,
which the robot software and the twin share. It refuses to touch interfaces
that already exist. `pixi run can-down` removes the buses, and so does a
reboot.

`twin`, `robot`, `view` and `pad` run side by side, each in its own terminal,
until Ctrl+C. `twin` simulates the hardware and reports what the motors and
the harness do. `robot` switches on the robot computer, the
[Roboto Origin Runtime](https://github.com/AntonVynohradov/Roboto-Origin-Runtime)
container, and runs on it the robot software, `roboparty_deploy`, which
drives the twin. It reports what the software does and starts it again
whenever it ends, for example after a safety stop. Ctrl+C switches the robot
computer off. The first start builds the container image. `view` shows the twin.
`pad` turns keys held in its terminal into a virtual gamepad, which the robot
software reads like a real one, and its H key switches the harness that holds
the robot. The terminal must report key releases through the kitty keyboard
protocol, as foot, kitty, Ghostty and Alacritty do. The pad needs write access
to `/dev/uinput`, which `sudo chown $USER /dev/uinput` grants until the next
reboot. `pixi run stop` stops the twin and switches off the robot computer.

The robot model is RoboParty's `rpo.xml`, from the
[`roboto_origin`](https://github.com/Roboparty/roboto_origin) revision that
[Czesio](https://github.com/machinekind/humanoid) pins.

## Licence

[MIT](LICENSE).
