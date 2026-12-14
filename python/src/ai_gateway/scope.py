"""scope() 上下文：按调用上下文覆盖来源字段（contextvars，线程/协程安全）。

web 服务典型用法——在中间件或处理器入口框定本次请求的使用人，作用域内
所有网关调用自动带上，不必每个调用点传 extra_headers：

    from ai_gateway import scope

    with scope(user="lisi", trace_id="biz-123"):
        client.chat.completions.create(...)   # X-GW-User=lisi

优先级：per-request extra_headers > scope() > 客户端默认值。
嵌套 scope 内层覆盖外层；async 任务内 contextvars 自动隔离。
"""

from __future__ import annotations

import contextvars
from collections.abc import Iterator
from contextlib import contextmanager

from ai_gateway.source import (
    HEADER_CONVERSATION,
    HEADER_MODULE,
    HEADER_TRACE,
    HEADER_USER,
    validate_module,
    validate_trace_id,
    validate_user,
)

_scope_headers: contextvars.ContextVar[dict[str, str] | None] = contextvars.ContextVar("ai_gateway_scope", default=None)


def current_scope_headers() -> dict[str, str]:
    """当前上下文生效的覆盖头（只读副本）。"""
    return dict(_scope_headers.get() or {})


@contextmanager
def scope(
    *,
    user: str | None = None,
    module: str | None = None,
    trace_id: str | None = None,
    conversation_id: str | None = None,
) -> Iterator[None]:
    """框定来源字段覆盖上下文。只传要覆盖的字段。"""
    overrides = dict(_scope_headers.get() or {})
    if user is not None:
        overrides[HEADER_USER] = validate_user(user)
    if module is not None:
        overrides[HEADER_MODULE] = validate_module(module)
    if trace_id is not None:
        overrides[HEADER_TRACE] = validate_trace_id(trace_id)
    if conversation_id is not None:
        overrides[HEADER_CONVERSATION] = conversation_id
    token = _scope_headers.set(overrides)
    try:
        yield
    finally:
        _scope_headers.reset(token)
