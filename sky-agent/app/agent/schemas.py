from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Intent = Literal[
    "list_orders", "order_detail", "remind", "cancel", "faq", "human", "chat", "clarify"
]


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Intent
    reference: Literal["explicit", "latest", "none"] = "none"
    order_number: str | None = Field(default=None, pattern=r"^\d{1,30}$")


class AgentChatRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = Field(default=None, max_length=100)


class AgentResponse(BaseModel):
    conversation_id: str
    answer: str
    pending_confirmation: dict | None = None
    citations: list[dict] = Field(default_factory=list)
