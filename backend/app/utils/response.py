from typing import Any

from app.core.context import get_trace_id


def ok(data: Any = None, message: str = "ok") -> dict[str, Any]:
    return {
        "code": 0,
        "message": message,
        "data": data,
        "traceId": get_trace_id(),
    }


def page(
    items: list[Any],
    page_number: int,
    page_size: int,
    total: int,
) -> dict[str, Any]:
    return {
        "list": items,
        "page": page_number,
        "pageSize": page_size,
        "total": total,
    }
