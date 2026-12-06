"""Standard API response envelope and error schemas following API.md."""

from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ErrorDetail(BaseModel):
    code: str
    message: str


class ApiResponse(BaseModel, Generic[T]):
    success: bool
    data: T | None = None
    error: ErrorDetail | None = None
    traceId: str


def ok(data: T, trace_id: str) -> ApiResponse[T]:
    return ApiResponse(success=True, data=data, error=None, traceId=trace_id)


def fail(code: str, message: str, trace_id: str) -> ApiResponse[None]:
    return ApiResponse(
        success=False,
        data=None,
        error=ErrorDetail(code=code, message=message),
        traceId=trace_id,
    )
