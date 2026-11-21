from fastapi import APIRouter

from app.api.routes.agent import router as agent
from app.api.routes.health import router as health

api_router = APIRouter()
api_router.include_router(agent)
api_router.include_router(health)
