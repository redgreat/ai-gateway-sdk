"""按请求覆盖来源字段的辅助函数。"""

from __future__ import annotations

from ai_gateway.source import (
    HEADER_CONVERSATION,
    HEADER_MODULE,
    HEADER_TRACE,
    HEADER_USER,
    validate_module,
    validate_trace_id,
    validate_user,
)


def source_headers(
    *,
    user: str | None = None,
    module: str | None = None,
    trace_id: str | None = None,
    conversation_id: str | None = None,
) -> dict[str, str]:
    """构造 per-request extra_headers，覆盖客户端默认来源字段。

    用法::

        client.chat.completions.create(
            model="gpt-5.2",
            messages=[...],
            extra_headers=source_headers(user="lisi", trace_id="biz-123"),
        )

    显式传入的 trace_id 在 SDK 内部重试间保持不变（自动生成的则每次尝试可能不同）。
    """
    headers: dict[str, str] = {}
    if user is not None:
        headers[HEADER_USER] = validate_user(user)
    if module is not None:
        headers[HEADER_MODULE] = validate_module(module)
    if trace_id is not None:
        headers[HEADER_TRACE] = validate_trace_id(trace_id)
    if conversation_id is not None:
        headers[HEADER_CONVERSATION] = conversation_id
    return headers
