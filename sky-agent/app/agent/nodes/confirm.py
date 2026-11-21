import time

from langgraph.types import interrupt

CONFIRMATIONS = {"确认", "是的", "确定", "确认取消", "确定取消"}


def parse_confirmation(message):
    return message.strip().rstrip("。！!") in CONFIRMATIONS


def make_confirm(ttl):
    def confirm(state):
        pending = state.get("pending")
        if not pending:
            return {"answer": "没有待确认的操作", "confirmed": False}
        reply = interrupt(
            {
                "action": pending["action"],
                "order_number": pending["order_number"],
                "expires_at": pending["created_at"] + ttl,
                "message": f"确认取消订单 {pending['order_number']} 吗？",
            }
        )
        if time.time() > pending["created_at"] + ttl:
            return {"answer": "确认已过期，请重新发起取消。", "pending": None, "confirmed": False}
        if not isinstance(reply, str) or not parse_confirmation(reply):
            return {
                "confirmed": False,
                "abandoned": True,
                "pending": None,
                "answer": "已放弃本次取消。",
            }
        return {"confirmed": True}

    return confirm
