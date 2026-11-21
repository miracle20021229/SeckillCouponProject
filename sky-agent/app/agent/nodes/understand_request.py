import logging

from app.agent.schemas import Decision

logger = logging.getLogger(__name__)


def make_understand_request(provider):
    def understand_request(state):
        try:
            decision = Decision.model_validate(provider.decide(state["message"]))
            return {"decision": decision.model_dump()}
        except Exception:
            logger.warning("llm_unavailable")
            return {
                "decision": {"intent": "clarify", "reference": "none"},
                "answer": "暂时无法理解您的请求，请补充订单号和需要办理的事项，或联系商家。",
            }

    return understand_request
