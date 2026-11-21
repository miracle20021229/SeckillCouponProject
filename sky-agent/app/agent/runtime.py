from langgraph.types import Command

from app.agent.graph import build_graph
from app.agent.schemas import AgentResponse
from app.core.context import ExecutionContext
from app.persistence.checkpoint import checkpoint_thread_id, conversation_id


class AgentRuntime:
    def __init__(self, provider, java, retriever, checkpoints, settings):
        self.checkpoints = checkpoints
        self.graph = build_graph(provider, java, retriever, checkpoints, settings)

    def run(self, principal, message, conversation=None):
        conversation = conversation_id(principal.user_id, conversation)
        context = ExecutionContext(principal.user_id, conversation, principal.token)
        key = checkpoint_thread_id(principal.user_id, conversation)
        config = {"configurable": {"thread_id": key}, "recursion_limit": 20}
        with self.checkpoints.lock(key):
            snapshot = self.graph.get_state(config)
            if snapshot.values and snapshot.values.get("user_id") != principal.user_id:
                raise ValueError("会话不属于当前用户")
            # A failed write node must never be automatically replayed on the next HTTP request.
            if snapshot.next and snapshot.next != ("confirm",):
                raise ValueError("上次请求未完成，请新建会话并查询订单状态")
            if snapshot.next == ("confirm",):
                result = self.graph.invoke(Command(resume=message), config, context=context)
                if result.get("abandoned") and message.strip().rstrip("。！!") not in {
                    "取消",
                    "不",
                    "否",
                    "不要",
                    "不确认",
                    "放弃",
                    "算了",
                }:
                    result = self.graph.invoke(
                        self._fresh(context, message), config, context=context
                    )
            else:
                result = self.graph.invoke(self._fresh(context, message), config, context=context)
            interrupts = result.get("__interrupt__", ())
            pending = interrupts[0].value if interrupts else None
            return AgentResponse(
                conversation_id=conversation,
                answer=pending["message"] if pending else result.get("answer", "请稍后再试。"),
                pending_confirmation=pending,
                citations=result.get("citations", []),
            )

    @staticmethod
    def _fresh(context, message):
        return {
            "message": message,
            "user_id": context.user_id,
            "conversation_id": context.conversation_id,
            "decision": {},
            "order": None,
            "pending": None,
            "confirmed": False,
            "abandoned": False,
            "answer": "",
            "result": None,
            "citations": [],
        }
