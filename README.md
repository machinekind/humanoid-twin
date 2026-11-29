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
```

`can-up` asks for `sudo` and creates the virtual CAN buses `can0` to `can3`,
which the robot software and the twin share. It refuses to touch interfaces
that already exist. `pixi run can-down` removes the buses, and so does a
reboot.

`twin`, `robot` and `view` run side by side, each in its own terminal, until
Ctrl+C. `twin` simulates the hardware and reports what the motors and the
harness do. `robot` runs `roboparty_deploy` in the
[Roboto Origin Runtime](https://github.com/AntonVynohradov/Roboto-Origin-Runtime)
container, which drives the twin and reports what the robot software does. Its
first start builds the container image. `view` shows the twin, and Tab opens the
panel whose Equality section switches the harness that holds the robot.
`pixi run stop` stops the twin from another terminal.

The robot model comes from
[`humanoid-lab`](https://github.com/machinekind/humanoid-lab).

## Licence

[MIT](LICENSE).
