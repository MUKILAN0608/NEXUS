import zmq
from typing import Any, Dict

from utils.logger import get_logger


class ZMQPublisher:
    def __init__(self, endpoint: str):
        self.log = get_logger(self.__class__.__name__)
        self.context = zmq.Context.instance()
        self.socket = self.context.socket(zmq.PUB)
        self.socket.bind(endpoint)
        self.log.info("ZeroMQ publisher bound to %s", endpoint)

    def publish(self, topic: str, payload: Dict[str, Any]) -> None:
        message = f"{topic} {payload}"
        self.socket.send_string(message)


class ZMQSubscriber:
    def __init__(self, endpoint: str, topic: str = ""):
        self.log = get_logger(self.__class__.__name__)
        self.context = zmq.Context.instance()
        self.socket = self.context.socket(zmq.SUB)
        self.socket.connect(endpoint)
        self.socket.setsockopt_string(zmq.SUBSCRIBE, topic)
        self.log.info("ZeroMQ subscriber connected to %s", endpoint)

    def receive(self) -> str:
        return self.socket.recv_string()
