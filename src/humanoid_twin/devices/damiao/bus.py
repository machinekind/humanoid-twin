"""The CAN buses on which the emulated motors answer the robot software."""

from typing import TYPE_CHECKING

import can

from humanoid_twin.devices.damiao.protocol import (
    REGISTER_ID,
    Responder,
    register_target,
)

if TYPE_CHECKING:
    from humanoid_twin.description.robot_config import RobotConfig
    from humanoid_twin.devices.damiao.motor import Motor


class MotorBus:
    """Answers every frame on the buses of robot.yaml for the motor it addresses."""

    def __init__(self, buses: dict[str, can.BusABC], config: RobotConfig, motors: list[Motor]):
        self._buses = buses
        self._responders = {
            (m.bus, m.can_id): Responder(m.can_id, motor) for m, motor in zip(config.motors, motors, strict=True)
        }
        self._reply_offset = config.master_id_offset

    @classmethod
    def open(cls, config: RobotConfig, motors: list[Motor], interfaces: dict[str, str] | None = None) -> MotorBus:
        """Listen on the SocketCAN interface of each bus name, unless
        interfaces maps a bus name to another interface."""
        interfaces = interfaces or {}
        return cls(
            {name: can.Bus(interface="socketcan", channel=interfaces.get(name, name)) for name in config.buses},
            config,
            motors,
        )

    @property
    def commands(self) -> int:
        """MIT commands received so far."""
        return sum(responder.commands for responder in self._responders.values())

    def responder(self, bus: str, can_id: int) -> Responder:
        return self._responders[(bus, can_id)]

    def update(self, time: float) -> None:
        for name, bus in self._buses.items():
            while (frame := bus.recv(timeout=0)) is not None:
                self._answer(name, bus, frame)

    def _answer(self, name: str, bus: can.BusABC, frame: can.Message) -> None:
        if frame.is_extended_id or frame.is_remote_frame or frame.is_error_frame or frame.dlc != 8:
            return
        data = bytes(frame.data)
        can_id = register_target(data) if frame.arbitration_id == REGISTER_ID else frame.arbitration_id
        responder = self._responders.get((name, can_id))
        if responder is None:
            return
        reply = responder.handle(frame.arbitration_id, data)
        if reply is None:
            return
        try:
            bus.send(can.Message(arbitration_id=can_id + self._reply_offset, data=reply, is_extended_id=False))
        except can.CanOperationError:
            pass  # A full transmit queue drops the reply, like an overloaded bus.

    def close(self) -> None:
        for bus in self._buses.values():
            bus.shutdown()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
