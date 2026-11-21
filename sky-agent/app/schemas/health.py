from pydantic import BaseModel


class HealthResponse(BaseModel):
    ready: bool
    components: dict[str, bool]
