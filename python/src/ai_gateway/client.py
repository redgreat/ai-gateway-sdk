"""AIGateway / AsyncAIGateway：openai 官方 SDK 子类，写法和官方一致。

- 构造时校验并固定 X-GW-System / X-GW-Module / X-GW-User 默认来源头；
- 每次请求自动注入新的 X-GW-Trace-Id（调用方在 extra_headers 里给了则不覆盖——
  注意：自动生成的 trace_id 在 SDK 内部重试的每次尝试间可能不同；需要跨重试
  稳定的业务追踪号时，请用 extra_headers 显式传）；
- 网关错误体 {code,message,details} 映射为 typed GatewayError（见 errors.py），
  同时仍是 openai.APIStatusError 的子类，`except openai.APIError` 照常可用；
- request_id 关联：错误对象上有 .request_id；成功响应用 with_raw_response
  读 X-Request-Id 响应头。
"""

from __future__ import annotations

from typing import Any

import httpx2 as httpx
import openai
from openai import AsyncOpenAI, OpenAI

from ai_gateway._version import __version__
from ai_gateway.errors import error_from_payload
from ai_gateway.scope import current_scope_headers
from ai_gateway.source import (
    HEADER_TRACE,
    Source,
    new_trace_id,
    validate_system,
)

DEFAULT_TIMEOUT = 60.0


def _unwrap_error(body: object) -> dict | None:
    """网关封套为 {"error": {code,message,details,request_id}}；也容忍扁平格式。"""
    if not isinstance(body, dict):
        return None
    inner = body.get("error")
    if isinstance(inner, dict) and isinstance(inner.get("code"), str):
        return inner
    if isinstance(body.get("code"), str) and "message" in body:
        return body
    return None


class _GatewayErrorMixin:
    """把网关错误体翻译为 typed GatewayError；非网关格式回落官方错误。"""

    def _make_status_error(self, err_msg: str, *, body: object, response: httpx.Response) -> openai.APIStatusError:
        payload = _unwrap_error(body)
        if payload is not None:
            return error_from_payload(payload, response=response)  # type: ignore[return-value]
        return super()._make_status_error(err_msg, body=body, response=response)  # type: ignore[misc]


class _TraceInjectMixin:
    """来源覆盖与 trace 注入。

    优先级：per-request extra_headers > scope() > 客户端默认值；
    X-GW-Trace-Id 都没有时每次请求自动生成。
    """

    def _build_headers(self, options: Any, *, retries_taken: int = 0) -> httpx.Headers:
        headers = super()._build_headers(options, retries_taken=retries_taken)  # type: ignore[misc]
        custom_keys = {key.lower() for key in (options.headers or {})}
        for key, value in current_scope_headers().items():
            if key.lower() not in custom_keys:
                headers[key] = value
        if HEADER_TRACE.lower() not in {key.lower() for key in headers}:
            headers[HEADER_TRACE] = new_trace_id()
        return headers


def _build_default_headers(
    source: Source,
    *,
    extra_default_headers: dict[str, str] | None,
) -> dict[str, str]:
    headers = source.headers(sdk_version=f"ai-gateway-sdk-python/{__version__}")
    # trace 不走 default_headers——每次请求在 _build_headers 里新生成
    headers.pop(HEADER_TRACE, None)
    if extra_default_headers:
        headers.update(extra_default_headers)
    return headers


class AIGateway(_GatewayErrorMixin, _TraceInjectMixin, OpenAI):
    """同步客户端。用法与 openai.OpenAI 完全一致：

        client = AIGateway(
            base_url="https://gw.example.com/api/v1",
            api_key="gw-xxx",
            system="sales_crm",
            module="contract_summary",
            user="zhangsan",
        )
        resp = client.chat.completions.create(model="gpt-5.2", messages=[...])

    按请求覆盖来源人 / 业务追踪号：

        client.chat.completions.create(
            ...,
            extra_headers=source_headers(user="lisi", trace_id="biz-123"),
        )
    """

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        system: str,
        module: str,
        user: str,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = 2,
        default_headers: dict[str, str] | None = None,
        http_client: httpx.Client | None = None,
        **kwargs: Any,
    ) -> None:
        source = Source(system=system, module=module, user=user)
        super().__init__(
            base_url=base_url,
            api_key=api_key,
            timeout=timeout,
            max_retries=max_retries,
            default_headers=_build_default_headers(source, extra_default_headers=default_headers),
            http_client=http_client,
            **kwargs,
        )
        self.source = source


class AsyncAIGateway(_GatewayErrorMixin, _TraceInjectMixin, AsyncOpenAI):
    """异步客户端，用法同 openai.AsyncOpenAI。"""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        system: str,
        module: str,
        user: str,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = 2,
        default_headers: dict[str, str] | None = None,
        http_client: httpx.AsyncClient | None = None,
        **kwargs: Any,
    ) -> None:
        validate_system(system)
        source = Source(system=system, module=module, user=user)
        super().__init__(
            base_url=base_url,
            api_key=api_key,
            timeout=timeout,
            max_retries=max_retries,
            default_headers=_build_default_headers(source, extra_default_headers=default_headers),
            http_client=http_client,
            **kwargs,
        )
        self.source = source
