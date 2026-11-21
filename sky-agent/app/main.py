import logging
from contextlib import ExitStack, asynccontextmanager

from fastapi import FastAPI

from app.agent.llm.provider import LLMProvider
from app.agent.runtime import AgentRuntime
from app.api.router import api_router
from app.clients.java import JavaClient
from app.core.config import get_settings
from app.persistence.checkpoint import PostgresCheckpoints
from app.rag.retrieval.service import KnowledgeRetriever


@asynccontextmanager
async def lifespan(app):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_settings()
    with ExitStack() as resources:
        checkpoints = PostgresCheckpoints(settings.checkpoint_url.get_secret_value())
        resources.callback(checkpoints.close)
        java = JavaClient(
            settings.java_base_url,
            timeout=settings.java_timeout,
            read_retries=settings.java_read_retries,
            token_header=settings.java_token_header,
        )
        resources.callback(java.close)
        retriever = KnowledgeRetriever(settings)
        resources.callback(retriever.close)
        app.state.checkpoints = checkpoints
        app.state.java = java
        app.state.retriever = retriever
        app.state.agent_runtime = AgentRuntime(
            LLMProvider(settings), java, retriever, checkpoints, settings
        )
        yield


app = FastAPI(title="Sky Agent", lifespan=lifespan)
app.include_router(api_router)
