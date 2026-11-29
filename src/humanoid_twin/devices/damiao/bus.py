"""SocketCAN buses that carry the frames of the emulated motors."""

import can

from humanoid_twin.description.robot_config import RobotConfig
from humanoid_twin.devices.damiao.motor import Motor
from humanoid_twin.devices.damiao.protocol import REGISTER_ID, Responder, register_target


class CanLink:
    """Routes the frames on the buses to the motors of robot.yaml and sends their replies.

    The twin listens on the interface of each bus name, unless interfaces maps
    a bus name to another interface.
    """

    def __init__(self, config: RobotConfig, motors: list[Motor], interfaces: dict[str, str] | None = None):
        interfaces = interfaces or {}
        self.buses = {
            name: can.Bus(interface="socketcan", channel=interfaces.get(name, name))
            for name in dict.fromkeys(m.bus for m in config.motors)
        }
        self.responders = {
            (m.bus, m.can_id): (i, Responder(m.can_id, motor))
            for i, (m, motor) in enumerate(zip(config.motors, motors))
        }
        self.master_id_offset = config.master_id_offset

    def service(self, rotor_angle, velocity, torque) -> None:
        """Answer every frame waiting on the buses, given the state of each motor."""
        for name, bus in self.buses.items():
            while (frame := bus.recv(timeout=0)) is not None:
                if frame.is_extended_id or frame.is_remote_frame or frame.is_error_frame or frame.dlc != 8:
                    continue
                data = bytes(frame.data)
                frame_id = frame.arbitration_id
                can_id = register_target(data) if frame_id == REGISTER_ID else frame_id
                target = self.responders.get((name, can_id))
                if target is None:
                    continue
                i, responder = target
                reply = responder.handle(frame_id, data, rotor_angle[i], velocity[i], torque[i])
                if reply is not None:
                    try:
                        bus.send(can.Message(arbitration_id=can_id + self.master_id_offset, data=reply, is_extended_id=False))
                    except can.CanOperationError:
                        pass  # A full transmit queue drops the reply, like an overloaded bus.

    def close(self) -> None:
        for bus in self.buses.values():
            bus.shutdown()
