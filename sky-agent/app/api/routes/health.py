from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter()


@router.get("/health")
def health(request: Request):
    checks = {
        "checkpoint": request.app.state.checkpoints.healthy(),
        "qdrant": request.app.state.retriever.healthy(),
        "java": request.app.state.java.reachable(),
    }
    return JSONResponse(
        {"ready": all(checks.values()), "components": checks},
        status_code=200 if all(checks.values()) else 503,
    )
