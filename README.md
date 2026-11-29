# humanoid-twin

A virtual twin of [Czesio](https://github.com/machinekind/humanoid), a
humanoid based on Roboto Origin. The robot software, `roboparty_deploy`, runs
unchanged against a MuJoCo simulation. The twin emulates the Damiao motors on
the virtual CAN buses `vcan0` to `vcan3` and the IMU on a pseudo-terminal. A
policy is then tested through the same drivers, threads, gamepad and safety
checks as on the robot.

## Run

```bash
pixi run view
```

The viewer shows the robot model built by
[`humanoid-lab`](https://github.com/machinekind/humanoid-lab).

## Licence

[MIT](LICENSE).
