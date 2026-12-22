from abc import ABC, abstractmethod
from models import Signal


class BaseNotifier(ABC):
    @abstractmethod
    def send(self, signals: list[Signal], channel_label: str = "SIGNALS") -> None:
        """Deliver a batch of signals to the target channel."""
        raise NotImplementedError