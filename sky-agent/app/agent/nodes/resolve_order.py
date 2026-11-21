import re
import time

from langgraph.runtime import Runtime

from app.clients.java import JavaError
from app.core.context import ExecutionContext
from app.tools.registry import TOOLS


def owned(order, user_id):
    return (
        isinstance(order, dict)
        and type(order.get("id")) is int
        and order["id"] > 0
        and order.get("userId") == user_id
    )


def make_resolve_order(java):
    def resolve_order(state, runtime: Runtime[ExecutionContext]):
        decision = state["decision"]
        action = decision["intent"]
        if action == "list_orders":
            return {}
        reference = decision.get("reference")
        number = decision.get("order_number")
        if reference == "explicit" and (
            not number or number not in re.findall(r"(?<!\d)\d+(?!\d)", state["message"])
        ):
            return {"answer": "请明确提供您要操作的订单号。"}
        if reference == "latest" and not re.search(
            r"最近一单|最新(?:的)?(?:一单|订单)|最后一单", state["message"]
        ):
            return {"answer": "请明确订单号，或说明要查询最近一单。"}
        if reference not in {"explicit", "latest"}:
            return {"answer": "请提供订单号，或明确说明最近一单。"}
        try:
            # Order number is NOT the database primary key. Resolve through scoped history.
            order = None
            for page in range(1, 51):
                data = java.history(runtime.context.token, page=page)
                records = data["records"]
                if any(not owned(item, runtime.context.user_id) for item in records):
                    raise JavaError("订单归属校验失败")
                if reference == "latest":
                    order = records[0] if records else None
                    break
                order = next((item for item in records if str(item.get("number")) == number), None)
                if order or not records or page * 20 >= data.get("total", 0):
                    break
            if order is None:
                raise JavaError("未在您的订单中找到该订单，请核对订单号")
            order = java.detail(runtime.context.token, order["id"])
            if not owned(order, runtime.context.user_id):
                raise JavaError("订单不存在或不属于当前用户")
            if reference == "explicit" and str(order.get("number")) != number:
                raise JavaError("订单信息发生变化，请重新查询")
            pending = None
            if TOOLS[action].confirmation:
                if order.get("status") not in (1, 2):
                    raise JavaError("该订单当前不能直接取消，请联系商家")
                pending = {
                    "user_id": runtime.context.user_id,
                    "action": action,
                    "order_id": order["id"],
                    "order_number": str(order["number"]),
                    "status": order["status"],
                    "created_at": time.time(),
                }
            return {"order": order, "pending": pending}
        except JavaError as error:
            return {"answer": str(error)}

    return resolve_order
