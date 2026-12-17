import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.context import trace_id_ctx


class TraceIdMiddleware(BaseHTTPMiddleware):
    """为每个请求生成/透传 traceId，并写入响应头。"""

    async def dispatch(self, request: Request, call_next) -> Response:
        trace_id = (request.headers.get("X-Request-Id") or "").strip()
        if not trace_id or len(trace_id) > 64:
            trace_id = uuid.uuid4().hex

        token = trace_id_ctx.set(trace_id)
        request.state.trace_id = trace_id
        try:
            response = await call_next(request)
            response.headers["X-Trace-Id"] = trace_id
            return response
        finally:
            trace_id_ctx.reset(token)


class OperationLogMiddleware(BaseHTTPMiddleware):
    """记录管理员写操作（不含登录、改密等敏感请求）。"""

    LOG_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
    SKIP_PATHS = {
        "/admin/v1/auth/login",
        "/admin/v1/auth/password",
        "/admin/v1/auth/logout",
    }

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        try:
            path = request.url.path
            if (
                request.method not in self.LOG_METHODS
                or not path.startswith("/admin/v1/")
                or path in self.SKIP_PATHS
            ):
                return response
            admin_id = getattr(request.state, "admin_id", None)
            if admin_id is None:
                return response

            segments = [item for item in path.split("/") if item]
            # /admin/v1/<resource>/<id>/<sub-action>
            target_type = segments[2] if len(segments) > 2 else None
            target_id = None
            if len(segments) > 3 and segments[3].isdigit():
                target_id = int(segments[3])
            queries = {}
            for key in request.query_params:
                values = request.query_params.getlist(key)
                queries[key] = values[0] if len(values) == 1 else values
            detail = {
                "method": request.method,
                "path": path,
                "status": response.status_code,
                "query": queries,
            }
            forwarded = request.headers.get("X-Forwarded-For", "")
            ip = (
                forwarded.split(",")[0].strip()
                if forwarded
                else (request.client.host if request.client else None)
            )

            from app.db.session import SessionLocal
            from app.models import OperationLog
            from app.utils.snowflake import next_id

            async with SessionLocal() as session:
                session.add(
                    OperationLog(
                        id=next_id(),
                        operator_type="admin",
                        operator_id=admin_id,
                        action=f"{request.method} {path}"[:100],
                        target_type=(target_type or "")[:30] or None,
                        target_id=target_id,
                        detail=detail,
                        ip=ip,
                        user_agent=(request.headers.get("User-Agent") or "")[:500]
                        or None,
                    )
                )
                await session.commit()
        except Exception:
            import logging

            logging.getLogger(__name__).exception("operation log write failed")
        return response
