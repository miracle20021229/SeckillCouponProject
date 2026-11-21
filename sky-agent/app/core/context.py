from dataclasses import dataclass, field


@dataclass(frozen=True)
class ExecutionContext:
    user_id: int
    conversation_id: str
    token: str = field(repr=False)
