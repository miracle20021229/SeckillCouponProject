from pydantic import BaseModel, Field


class OrderArguments(BaseModel):
    order_id: int = Field(gt=0)


class ListArguments(BaseModel):
    page: int = Field(default=1, ge=1)
