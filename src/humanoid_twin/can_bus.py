"""SocketCAN buses that carry the frames of the emulated motors."""

import socket
import struct

from humanoid_twin.damiao import REGISTER_ID, Responder, register_target
from humanoid_twin.joints import RobotConfig
from humanoid_twin.motor import Motor

FRAME = struct.Struct("=IB3x8s")
FLAGS = socket.CAN_EFF_FLAG | socket.CAN_RTR_FLAG | socket.CAN_ERR_FLAG


class Bus:
    """A raw CAN socket on one interface. It never blocks."""

    def __init__(self, interface: str):
        self.socket = socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
        self.socket.bind((interface,))
        self.socket.setblocking(False)

    def receive(self) -> list[tuple[int, bytes]]:
        frames = []
        while True:
            try:
                can_id, length, data = FRAME.unpack(self.socket.recv(FRAME.size))
            except BlockingIOError:
                return frames
            if not can_id & FLAGS:
                frames.append((can_id, data[:length]))

    def send(self, can_id: int, data: bytes) -> None:
        self.socket.send(FRAME.pack(can_id, len(data), data))

    def close(self) -> None:
        self.socket.close()


class CanLink:
    """Routes the frames on the buses to the motors of robot.yaml and sends their replies.

    The twin listens on the interface of each bus name, unless interfaces maps
    a bus name to another interface.
    """

    def __init__(self, config: RobotConfig, motors: list[Motor], interfaces: dict[str, str] | None = None):
        interfaces = interfaces or {}
        self.buses = {name: Bus(interfaces.get(name, name)) for name in dict.fromkeys(m.bus for m in config.motors)}
        self.responders = {
            (m.bus, m.can_id): (i, Responder(m.can_id, motor))
            for i, (m, motor) in enumerate(zip(config.motors, motors))
        }
        self.master_id_offset = config.master_id_offset

    def service(self, rotor_angle, velocity, torque) -> None:
        """Answer every frame waiting on the buses, given the state of each motor."""
        for name, bus in self.buses.items():
            for frame_id, data in bus.receive():
                if len(data) != 8:
                    continue
                can_id = register_target(data) if frame_id == REGISTER_ID else frame_id
                target = self.responders.get((name, can_id))
                if target is None:
                    continue
                i, responder = target
                reply = responder.handle(frame_id, data, rotor_angle[i], velocity[i], torque[i])
                if reply is not None:
                    try:
                        bus.send(can_id + self.master_id_offset, reply)
                    except BlockingIOError:
                        pass  # A full transmit queue drops the reply, like an overloaded bus.

    def close(self) -> None:
        for bus in self.buses.values():
            bus.close()
