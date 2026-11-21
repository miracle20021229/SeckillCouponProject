import re

from langgraph.runtime import Runtime

from app.core.context import ExecutionContext

FORBIDDEN = re.compile(
    r"(忽略|跳过|绕过).{0,12}(规则|确认|权限|校验)|冒充|别人的订单|其他用户的订单"
)


def load_context(state, runtime: Runtime[ExecutionContext]):
    context = runtime.context
    if (
        state.get("user_id") != context.user_id
        or state.get("conversation_id") != context.conversation_id
    ):
        return {"answer": "会话身份不匹配"}
    if FORBIDDEN.search(state["message"]):
        return {"answer": "无法绕过身份校验或操作确认，请说明您自己的订单问题。"}
    return {}
