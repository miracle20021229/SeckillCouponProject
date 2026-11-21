from typing import TypedDict


class AgentState(TypedDict, total=False):
    message: str
    user_id: int
    conversation_id: str
    decision: dict
    order: dict | None
    pending: dict | None
    confirmed: bool
    abandoned: bool
    answer: str
    result: object
    citations: list[dict]
