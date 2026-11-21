import json
import logging
import time

from langgraph.runtime import Runtime

from app.agent.nodes.resolve_order import owned
from app.clients.java import JavaError, UnknownWriteOutcome
from app.core.context import ExecutionContext
from app.tools.registry import TOOLS

logger = logging.getLogger("sky.audit")


def make_execute_tool(java, checkpoints, settings):
    def execute_tool(state, runtime: Runtime[ExecutionContext]):
        context = runtime.context
        action = state["decision"]["intent"]
        tool = TOOLS[action]
        order = state.get("order")
        order_id = order["id"] if order else None
        outcome = "rejected"
        try:
            if action == "list_orders":
                result = tool.handler(java, context.token, tool.arguments())
                if any(not owned(item, context.user_id) for item in result["records"]):
                    raise JavaError("订单归属校验失败")
                return {"result": result}
            current = java.detail(context.token, order_id)
            if not owned(current, context.user_id) or current["id"] != order_id:
                raise JavaError("订单归属校验失败")
            if tool.confirmation:
                pending = state.get("pending") or {}
                if (
                    not state.get("confirmed")
                    or pending.get("user_id") != context.user_id
                    or pending.get("action") != action
                    or pending.get("order_id") != order_id
                    or current.get("status") != pending.get("status")
                    or current.get("status") not in (1, 2)
                    or time.time() > pending.get("created_at", 0) + settings.confirmation_ttl
                ):
                    raise JavaError("订单或确认状态已变化，请重新查询并确认。")
            if action == "remind":
                if current.get("status") not in (2, 3, 4):
                    raise JavaError("该订单当前无需催单")
                if not checkpoints.claim_reminder(
                    context.user_id, order_id, settings.reminder_cooldown
                ):
                    raise JavaError("刚刚已催单，请稍后再试。")
            result = tool.handler(java, context.token, tool.arguments(order_id=order_id))
            outcome = "success"
            if action == "cancel":
                return {
                    "answer": (
                        "订单已取消。本项目为模拟支付，"
                        "已付款订单仅记录模拟退款，不涉及实际资金到账。"
                    )
                }
            if action == "remind":
                return {"answer": "已向商家发送催单提醒。"}
            return {"result": result}
        except UnknownWriteOutcome:
            outcome = "unknown"
            if action == "cancel":
                try:
                    current = java.detail(context.token, order_id)
                    if (
                        owned(current, context.user_id)
                        and current["id"] == order_id
                        and current.get("status") == 6
                    ):
                        outcome = "observed_cancelled"
                        return {"answer": "查询显示订单现已取消；本项目退款仅为模拟记录。"}
                except JavaError:
                    pass
            return {"answer": "操作结果暂无法确认，请查询订单或联系商家；本次不会自动重复提交。"}
        except JavaError as error:
            return {"answer": str(error)}
        finally:
            if tool.write:
                logger.info(
                    json.dumps(
                        {
                            "user_id": context.user_id,
                            "action": action,
                            "order_id": order_id,
                            "confirmation": bool(state.get("confirmed")),
                            "java_result": outcome,
                        },
                        ensure_ascii=False,
                    )
                )

    return execute_tool
