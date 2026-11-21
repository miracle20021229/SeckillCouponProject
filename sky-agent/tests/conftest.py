import copy
from types import SimpleNamespace

import pytest

from app.agent.runtime import AgentRuntime
from app.agent.schemas import Decision
from app.auth.models import Principal
from app.clients.java import JavaError
from app.persistence.checkpoint import MemoryCheckpoints


class FakeLLM:
    def __init__(self):
        self.decision = Decision(intent="cancel", reference="explicit", order_number="12345")
        self.failure = False

    def decide(self, message):
        if self.failure:
            raise RuntimeError("provider failed")
        return self.decision


class FakeJava:
    def __init__(self):
        self.order = {"id": 10, "number": "12345", "userId": 1, "status": 2}
        self.writes = []
        self.failure = None

    def history(self, token, page=1, page_size=20):
        return {"records": [copy.deepcopy(self.order)], "total": 1}

    def detail(self, token, order_id):
        if order_id != self.order["id"]:
            raise JavaError("not found")
        return copy.deepcopy(self.order)

    def cancel(self, token, order_id):
        self.writes.append(("cancel", order_id))
        if self.failure:
            raise self.failure
        self.order["status"] = 6

    def remind(self, token, order_id):
        self.writes.append(("remind", order_id))
        if self.failure:
            raise self.failure


class FakeRetriever:
    def retrieve(self, text):
        return [
            {
                "chunk_id": "refund#1",
                "title": "退款说明",
                "document_id": "refund",
                "content": "本项目退款仅为模拟，不涉及真实到账。",
            }
        ]


@pytest.fixture
def system():
    settings = SimpleNamespace(confirmation_ttl=300, reminder_cooldown=60)
    provider, java, retriever, checkpoints = (
        FakeLLM(),
        FakeJava(),
        FakeRetriever(),
        MemoryCheckpoints(),
    )
    runtime = AgentRuntime(provider, java, retriever, checkpoints, settings)
    return SimpleNamespace(
        runtime=runtime,
        provider=provider,
        java=java,
        retriever=retriever,
        checkpoints=checkpoints,
        settings=settings,
        principal=Principal(1, "secret-test-token"),
    )
