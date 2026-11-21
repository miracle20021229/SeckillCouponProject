import logging

from app.rag.answer_generator import generate_answer


def make_retrieve_knowledge(retriever):
    def retrieve_knowledge(state):
        try:
            return generate_answer(retriever.retrieve(state["message"]))
        except Exception:
            logging.getLogger(__name__).warning("knowledge_unavailable")
            return {"answer": "知识服务暂不可用，请稍后再试或联系商家。", "citations": []}

    return retrieve_knowledge
