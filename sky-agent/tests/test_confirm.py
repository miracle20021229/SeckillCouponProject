import pytest

from app.agent.nodes.confirm import parse_confirmation


@pytest.mark.parametrize("text", ["确认", "是的", "确认取消！"])
def test_explicit_chinese_confirmation(text):
    assert parse_confirmation(text)


@pytest.mark.parametrize("text", ["不确认", "确认吗", "确认但先查一下", "yes", "随便"])
def test_ambiguous_confirmation_rejected(text):
    assert not parse_confirmation(text)


def test_confirm_executes_once(system):
    first = system.runtime.run(system.principal, "取消订单12345")
    assert first.pending_confirmation
    assert not system.java.writes
    system.runtime.run(system.principal, "确认", first.conversation_id)
    system.runtime.run(system.principal, "确认", first.conversation_id)
    assert system.java.writes == [("cancel", 10)]


def test_reject_does_not_execute(system):
    first = system.runtime.run(system.principal, "取消订单12345")
    result = system.runtime.run(system.principal, "放弃", first.conversation_id)
    assert "放弃" in result.answer
    assert not system.java.writes


def test_expired_confirmation(system, monkeypatch):
    first = system.runtime.run(system.principal, "取消订单12345")
    monkeypatch.setattr(
        "app.agent.nodes.confirm.time.time", lambda: first.pending_confirmation["expires_at"] + 1
    )
    result = system.runtime.run(system.principal, "确认", first.conversation_id)
    assert "过期" in result.answer
    assert not system.java.writes
