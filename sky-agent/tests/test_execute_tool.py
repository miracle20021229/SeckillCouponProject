import json
import logging

from app.agent.schemas import Decision
from app.clients.java import UnknownWriteOutcome


def test_changed_status_rejected(system):
    first = system.runtime.run(system.principal, "取消订单12345")
    system.java.order["status"] = 3
    result = system.runtime.run(system.principal, "确认", first.conversation_id)
    assert "变化" in result.answer
    assert not system.java.writes


def test_timeout_unknown_and_audit(system, caplog):
    first = system.runtime.run(system.principal, "取消订单12345")
    system.java.failure = UnknownWriteOutcome()
    with caplog.at_level(logging.INFO, logger="sky.audit"):
        result = system.runtime.run(system.principal, "确认", first.conversation_id)
    assert "无法确认" in result.answer
    assert len(system.java.writes) == 1
    record = json.loads(caplog.records[-1].message)
    assert {"user_id", "action", "order_id", "confirmation", "java_result"} <= record.keys()
    assert record["java_result"] == "unknown"
    assert system.principal.token not in caplog.text


def test_timeout_queries_status(system):
    first = system.runtime.run(system.principal, "取消订单12345")

    def cancel(token, order_id):
        system.java.writes.append(("cancel", order_id))
        system.java.order["status"] = 6
        raise UnknownWriteOutcome()

    system.java.cancel = cancel
    result = system.runtime.run(system.principal, "确认", first.conversation_id)
    assert "现已取消" in result.answer
    assert len(system.java.writes) == 1


def test_reminder_rate_limit_across_conversations(system):
    system.provider.decision = Decision(intent="remind", reference="explicit", order_number="12345")
    system.runtime.run(system.principal, "催单12345")
    second = system.runtime.run(system.principal, "催单12345")
    assert "稍后" in second.answer
    assert system.java.writes == [("remind", 10)]
