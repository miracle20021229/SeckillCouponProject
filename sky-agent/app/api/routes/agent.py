import logging

from fastapi import APIRouter, Depends, HTTPException

from app.agent.schemas import AgentChatRequest, AgentResponse
from app.api.dependencies import get_agent_runtime
from app.auth.dependencies import get_current_principal
from app.auth.models import Principal

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/chat", response_model=AgentResponse)
def chat(
    request: AgentChatRequest,
    principal: Principal = Depends(get_current_principal),
    runtime=Depends(get_agent_runtime),
):
    try:
        return runtime.run(principal, request.message, request.conversation_id)
    except ValueError as error:
        raise HTTPException(403, str(error)) from error

    except Exception as error:
        logging.getLogger(__name__).error(
            "agent_unavailable", extra={"error_type": type(error).__name__}
        )
        raise HTTPException(
            503, "服务暂不可用，请查询订单状态后再试，勿重复提交写操作。"
        ) from error
