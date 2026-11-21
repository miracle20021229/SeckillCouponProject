from langgraph.graph import END, START, StateGraph

from app.agent.nodes.confirm import make_confirm
from app.agent.nodes.execute_tool import make_execute_tool
from app.agent.nodes.load_context import load_context
from app.agent.nodes.resolve_order import make_resolve_order
from app.agent.nodes.respond import respond
from app.agent.nodes.retrieve_knowledge import make_retrieve_knowledge
from app.agent.nodes.understand_request import make_understand_request
from app.agent.state import AgentState
from app.core.context import ExecutionContext
from app.tools.registry import TOOLS


def build_graph(provider, java, retriever, checkpoints, settings):
    graph = StateGraph(AgentState, context_schema=ExecutionContext)
    graph.add_node("load_context", load_context)
    graph.add_node("understand_request", make_understand_request(provider))
    graph.add_node("resolve_order", make_resolve_order(java))
    graph.add_node("confirm", make_confirm(settings.confirmation_ttl))
    graph.add_node("execute_tool", make_execute_tool(java, checkpoints, settings))
    graph.add_node("retrieve_knowledge", make_retrieve_knowledge(retriever))
    graph.add_node("respond", respond)
    graph.add_edge(START, "load_context")
    graph.add_conditional_edges(
        "load_context", lambda s: "respond" if s.get("answer") else "understand_request"
    )
    graph.add_conditional_edges(
        "understand_request",
        lambda s: (
            "respond"
            if s.get("answer")
            else (
                "resolve_order"
                if s["decision"]["intent"] in TOOLS
                else "retrieve_knowledge"
                if s["decision"]["intent"] == "faq"
                else "respond"
            )
        ),
    )
    graph.add_conditional_edges(
        "resolve_order",
        lambda s: (
            "respond"
            if s.get("answer")
            else ("confirm" if TOOLS[s["decision"]["intent"]].confirmation else "execute_tool")
        ),
    )
    graph.add_conditional_edges(
        "confirm", lambda s: "execute_tool" if s.get("confirmed") else "respond"
    )
    graph.add_edge("execute_tool", "respond")
    graph.add_edge("retrieve_knowledge", "respond")
    graph.add_edge("respond", END)
    return graph.compile(checkpointer=checkpoints.saver)
