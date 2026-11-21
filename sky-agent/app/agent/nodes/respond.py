def respond(state):
    if state.get("answer"):
        return {"pending": None, "confirmed": False}
    intent = state.get("decision", {}).get("intent")
    result = state.get("result")
    if isinstance(result, dict):
        records = result.get("records", [result])
        labels = {1: "待付款", 2: "待接单", 3: "已接单", 4: "派送中", 5: "已完成", 6: "已取消"}
        answer = "\n".join(
            f"订单 {item.get('number', '')}：{labels.get(item.get('status'), '状态未知')}"
            for item in records
        )
        if "records" in result:
            answer = answer or "暂无订单。"
            if result.get("total", 0) > len(records):
                answer += "\n以上为最近20条订单，更多订单请到订单页面查看。"
    elif intent == "human":
        answer = "请通过订单页面联系商家；当前客服不提供自动转接人工。"
    elif intent == "chat":
        answer = "您好，我可以帮您查订单、催单、取消未接单订单和解答外卖相关问题。"
    else:
        answer = "请补充订单号和需要办理的事项。"
    return {"answer": answer, "pending": None, "confirmed": False}
