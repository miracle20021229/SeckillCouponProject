from typing import Protocol

from app.agent.schemas import Decision


class DecisionProvider(Protocol):
    def decide(self, message: str) -> Decision: ...
