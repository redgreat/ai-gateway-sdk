"""ai-gateway-sdk：企业 AI 网关 Python SDK。

基于官方 openai SDK，写法和官方一致；自动携带来源字段与 trace_id，
网关错误映射为 typed 异常（同时仍是 openai.APIStatusError）。
"""

from __future__ import annotations

from ai_gateway._version import __version__
from ai_gateway.client import AIGateway, AsyncAIGateway
from ai_gateway.errors import (
    Conflict,
    Forbidden,
    GatewayError,
    InternalError,
    InvalidApiKey,
    Killed,
    ModalityMismatch,
    ModelNotPublished,
    NoAvailableUpstream,
    NotFound,
    RateLimited,
    SdkVersionTooOld,
    SourceFieldRequired,
    SystemMismatch,
    Unauthenticated,
    Unavailable,
    UpstreamError,
    ValidationFailed,
)
from ai_gateway.helpers import source_headers
from ai_gateway.scope import current_scope_headers, scope
from ai_gateway.source import Source, SourceFieldError, new_trace_id

__all__ = [
    "AIGateway",
    "AsyncAIGateway",
    "Conflict",
    "Forbidden",
    "GatewayError",
    "InternalError",
    "InvalidApiKey",
    "Killed",
    "ModalityMismatch",
    "ModelNotPublished",
    "NoAvailableUpstream",
    "NotFound",
    "RateLimited",
    "SdkVersionTooOld",
    "Source",
    "SourceFieldError",
    "SourceFieldRequired",
    "SystemMismatch",
    "Unauthenticated",
    "Unavailable",
    "UpstreamError",
    "ValidationFailed",
    "__version__",
    "current_scope_headers",
    "new_trace_id",
    "scope",
    "source_headers",
]
