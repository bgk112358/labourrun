import logging
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.context import get_trace_id

logger = logging.getLogger(__name__)


class AppError(Exception):
    """业务异常，默认 HTTP 200 + 业务码，符合接口契约。"""

    def __init__(
        self,
        code: int,
        message: str,
        http_status: int = 200,
        data: Any = None,
    ) -> None:
        self.code = code
        self.message = message
        self.http_status = http_status
        self.data = data
        super().__init__(message)


def _trace_id(request: Request | None = None) -> str:
    if request is not None:
        value = getattr(request.state, "trace_id", None)
        if value:
            return str(value)
    return get_trace_id()


def error_body(
    code: int,
    message: str,
    data: Any = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    return {
        "code": code,
        "message": message,
        "data": data,
        "traceId": trace_id or get_trace_id(),
    }


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.http_status,
        content=error_body(exc.code, exc.message, exc.data, _trace_id(request)),
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = []
    for item in exc.errors():
        location = [
            str(part)
            for part in item.get("loc", ())
            if part not in ("body", "query", "path")
        ]
        errors.append(
            {
                "field": ".".join(location) or "request",
                "message": item.get("msg", "参数不合法"),
            }
        )
    return JSONResponse(
        status_code=200,
        content=error_body(
            40003, "参数校验失败", {"errors": errors}, _trace_id(request)
        ),
    )


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    code = {
        401: 40001,
        403: 40002,
        404: 40401,
        429: 40004,
    }.get(exc.status_code, 40000)

    default_messages = {
        401: "未登录或登录已过期",
        403: "无权限",
        404: "资源不存在",
        429: "请求过于频繁",
    }

    detail = exc.detail
    data = None
    if isinstance(detail, dict):
        code = int(detail.get("code", code))
        message = str(detail.get("message") or detail.get("detail") or "请求失败")
        data = detail.get("data")
    elif detail in (None, "Not Found", "Method Not Allowed"):
        message = default_messages.get(exc.status_code, "请求失败")
    else:
        message = str(detail)

    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(code, message, data, _trace_id(request)),
    )


async def unhandled_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    logger.exception("unhandled exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content=error_body(50000, "服务端错误", None, _trace_id(request)),
    )
