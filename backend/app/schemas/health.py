"""Public health and error contracts, with no connection metadata."""

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    code: str
    message: str
    correlation_id: str


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


class Health(BaseModel):
    status: str
    dependencies: dict[str, str] = {}
