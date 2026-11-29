# humanoid-twin

A virtual twin of [Czesio](https://github.com/machinekind/humanoid), a
humanoid based on Roboto Origin. The robot software, `roboparty_deploy`, runs
unchanged against a MuJoCo simulation. The twin emulates the Damiao motors on
virtual CAN buses and the IMU on a pseudo-terminal. A policy is then tested
through the same drivers, threads, gamepad and safety checks as on the robot.

## Run

```bash
sudo scripts/can.sh up
pixi run twin
```

The robot software finds its motors on `can0` to `can3`. Its IMU is the
pseudo-terminal that `.cache/ttyIMU` points to, which takes the place of
`/dev/ttyUSB0`. The robot model comes from
[`humanoid-lab`](https://github.com/machinekind/humanoid-lab).

`pixi run view` shows the twin without the robot software, its motors holding
the home pose.

## Licence

[MIT](LICENSE).
