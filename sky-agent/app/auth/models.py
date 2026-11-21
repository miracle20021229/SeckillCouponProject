from dataclasses import dataclass, field


@dataclass(frozen=True)
class Principal:
    user_id: int
    token: str = field(repr=False)
