# Robot model

The twin simulates the body with the MJCF that `humanoid-lab` builds from
RoboParty's `rpo.xml`. Its joints are in the order of the motors on the robot.
The joints are driven differently from the robot, whose motors and ankle
linkage are described in
[Control](https://github.com/machinekind/humanoid/blob/master/docs/control.md).

**Joint drive.** In the
[`deploy_pd`](https://github.com/machinekind/humanoid-lab/blob/cc3f923be2cc41b5bdcc085ea94cd84079f70f91/robots/roboto_origin/actuators/deploy_pd.yaml)
preset, each joint has a PD controller inside MuJoCo with fixed gains. On the
robot, the gains come with every MIT command, and the motor computes the
torque. The twin therefore drives each joint by torque and computes the torque
with the MIT law of the emulated motor.

**Ankles.** The model has ankle pitch and roll as two serial joints, each with
its own actuator. On the robot, two motors drive both joints through rods, so
the motor angles and torques differ from the joint ones. `roboparty_deploy`
converts between them with the linkage model in
[`decouple_rpo.hpp`](https://github.com/Roboparty/roboto_origin/blob/d94afba45ef029c5f77a268751ee638cc64c84d0/modules/roboparty_deploy/src/inference/src/utils/decouple_rpo.hpp),
which is licensed under GPL-3.0. `ankle.py` solves the same rod geometry
independently and gives the same motor angles. The rods cannot reach every
combination of pitch and roll that the joint ranges of the model allow. Past
their reach, the twin reports the motor angle at which the rod comes closest.

**Motors.** The model knows only joints.
[`robot.yaml`](https://github.com/Roboparty/roboto_origin/blob/d94afba45ef029c5f77a268751ee638cc64c84d0/modules/roboparty_deploy/src/inference/robots/rpo/robot.yaml)
assigns each motor its bus, CAN ID, model, direction and zero offset.

**Torque limits.** The model limits the torque to 120 N·m on the joints with
DM-J10010L motors and to 27 N·m on those with DM-J4340P motors, the limits
RoboParty trains with. The twin limits each emulated motor to the same value.
The MIT frames encode the torque in ±200 N·m and ±28 N·m.

**Motor dynamics.** The joint `armature`, `damping` and `frictionloss` are
small values from `rpo.xml`, not measured on the motors. The torque does not
fall with speed.
