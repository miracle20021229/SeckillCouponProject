from fastapi import Request


def get_agent_runtime(request: Request):
    return request.app.state.agent_runtime
