# humanoid-twin

A virtual twin of [Czesio](https://github.com/machinekind/humanoid), a
humanoid based on Roboto Origin. The robot software, `roboparty_deploy`, runs
unchanged against a MuJoCo simulation. The twin emulates the Damiao motors on
virtual CAN buses and the IMU on a pseudo-terminal. A policy is then tested
through the same drivers, threads, gamepad and safety checks as on the robot.

## Run

The twin needs Linux with the `vcan` kernel module and `sudo`. Pixi installs
everything else.

```bash
pixi run can-up
pixi run twin
```

`can-up` asks for `sudo` and creates the virtual CAN buses `can0` to `can3`,
which the robot software and the twin share. It refuses to touch interfaces
that already exist. `pixi run can-down` removes the buses, and so does a
reboot.

The robot software opens the IMU at the pseudo-terminal that `.cache/ttyIMU`
points to, in place of `/dev/ttyUSB0`. The robot model comes from
[`humanoid-lab`](https://github.com/machinekind/humanoid-lab).

`pixi run view` shows the running twin. Tab opens the panel whose Equality
section switches the harness that holds the robot. `pixi run stop` stops the
twin.

## Licence

[MIT](LICENSE).
