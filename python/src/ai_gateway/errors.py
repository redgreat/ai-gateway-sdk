"""网关错误映射：按 code 判断，不看 message。

所有错误都是 openai.APIStatusError 子类——存量 `except openai.APIError` 代码兼容；
新代码按 typed 错误捕获：

    try:
        ...
    except RateLimited as exc:
        retry_after = exc.retry_after
    except GatewayError as exc:
        log(exc.code, exc.request_id)
"""

from __future__ import annotations

from typing import Any

import httpx2 as httpx
import openai


class GatewayError(openai.APIStatusError):
    """网关返回的业务错误基类。"""

    code = "GATEWAY_ERROR"

    def __init__(
        self,
        message: str,
        *,
        response: httpx.Response,
        body: object,
        code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message or code or self.code, response=response, body=body)
        if code:
            self.code = code  # type: ignore[misc]
        self.details: dict[str, Any] = details or {}

    def __repr__(self) -> str:
        return f"{type(self).__name__}(code={self.code!r}, status={self.status_code}, request_id={self.request_id!r})"


class InvalidApiKey(GatewayError):
    code = "INVALID_API_KEY"


class SourceFieldRequired(GatewayError):
    code = "SOURCE_FIELD_REQUIRED"

    @property
    def missing(self) -> list[str]:
        return list(self.details.get("missing", []))


class SystemMismatch(GatewayError):
    code = "SYSTEM_MISMATCH"


class SdkVersionTooOld(GatewayError):
    code = "SDK_VERSION_TOO_OLD"


class ModelNotPublished(GatewayError):
    code = "MODEL_NOT_PUBLISHED"


class NoAvailableUpstream(GatewayError):
    code = "NO_AVAILABLE_UPSTREAM"


class Killed(GatewayError):
    """调用被关停（一键关停生效中）。运维语义：不要无脑重试。"""

    code = "KILLED"


class ModalityMismatch(GatewayError):
    code = "MODALITY_MISMATCH"


class RateLimited(GatewayError):
    """限额命中。retry_after 秒数 / layer 从 details 取（网关口径）。"""

    code = "RATE_LIMITED"

    @property
    def retry_after(self) -> float | None:
        value = self.details.get("retry_after")
        return float(value) if value is not None else None

    @property
    def layer(self) -> str | None:
        value = self.details.get("layer")
        return str(value) if value is not None else None


class UpstreamError(GatewayError):
    """上游返回错误被网关透传。"""

    code = "UPSTREAM_ERROR"


class Unauthenticated(GatewayError):
    code = "UNAUTHENTICATED"


class Forbidden(GatewayError):
    code = "FORBIDDEN"


class NotFound(GatewayError):
    code = "NOT_FOUND"


class ValidationFailed(GatewayError):
    code = "VALIDATION_FAILED"


class Conflict(GatewayError):
    code = "CONFLICT"


class InternalError(GatewayError):
    code = "INTERNAL_ERROR"


class Unavailable(GatewayError):
    code = "UNAVAILABLE"


_CODE_MAP: dict[str, type[GatewayError]] = {
    cls.code: cls
    for cls in (
        InvalidApiKey,
        SourceFieldRequired,
        SystemMismatch,
        SdkVersionTooOld,
        ModelNotPublished,
        NoAvailableUpstream,
        Killed,
        ModalityMismatch,
        RateLimited,
        UpstreamError,
        Unauthenticated,
        Forbidden,
        NotFound,
        ValidationFailed,
        Conflict,
        InternalError,
        Unavailable,
    )
}


def error_from_payload(payload: dict[str, Any], *, response: httpx.Response) -> GatewayError:
    """按响应体 {code,message,details} 构造 typed 错误。未知码归 GatewayError。"""
    code = str(payload.get("code") or "")
    cls = _CODE_MAP.get(code, GatewayError)
    message = str(payload.get("message") or "")
    details = payload.get("details")
    return cls(
        message,
        response=response,
        body=payload,
        code=code or None,
        details=details if isinstance(details, dict) else {},
    )
