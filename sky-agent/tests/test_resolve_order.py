from app.agent.schemas import Decision


def test_hallucinated_number_rejected(system):
    result = system.runtime.run(system.principal, "取消订单99999")
    assert result.pending_confirmation is None
    assert not system.java.writes


def test_foreign_order_rejected(system):
    system.java.order["userId"] = 2
    result = system.runtime.run(system.principal, "取消订单12345")
    assert result.pending_confirmation is None
    assert not system.java.writes


def test_latest_resolves_and_fabricated_latest_rejected(system):
    system.provider.decision = Decision(intent="order_detail", reference="latest")
    result = system.runtime.run(system.principal, "查最近一单")
    assert "12345" in result.answer
    result = system.runtime.run(system.principal, "帮我查单")
    assert "12345" not in result.answer


def test_database_id_is_not_order_number(system):
    system.provider.decision = Decision(intent="cancel", reference="explicit", order_number="10")
    result = system.runtime.run(system.principal, "取消订单10")
    assert result.pending_confirmation is None
