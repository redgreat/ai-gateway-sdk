"""来源字段：本地校验与网关完全一致（正则同源），失败在客户端侧就报，不出网。"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

SYSTEM_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,31}$")
MODULE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
USER_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._@-]{0,63}$")
TRACE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")

HEADER_SYSTEM = "X-GW-System"
HEADER_MODULE = "X-GW-Module"
HEADER_USER = "X-GW-User"
HEADER_TRACE = "X-GW-Trace-Id"
HEADER_SDK = "X-GW-Sdk-Version"
HEADER_CONVERSATION = "X-GW-Conversation-Id"


class SourceFieldError(ValueError):
    """来源字段不合法（本地校验，尚未出网）。"""


def new_trace_id() -> str:
    return uuid.uuid4().hex


def validate_system(code: str) -> str:
    if not code or not SYSTEM_PATTERN.match(code):
        raise SourceFieldError(f"system 编码不合法：{code!r}（小写字母开头，字母/数字/下划线，2-32 位）")
    return code


def validate_module(module: str) -> str:
    if not module or not MODULE_PATTERN.match(module):
        raise SourceFieldError(f"module 不合法：{module!r}（字母数字开头，可含 . _ -，最长 64）")
    return module


def validate_user(user: str) -> str:
    if not user or not USER_PATTERN.match(user):
        raise SourceFieldError(f"user 不合法：{user!r}（字母数字开头，可含 . _ @ -，最长 64）")
    return user


def validate_trace_id(trace_id: str) -> str:
    if not TRACE_PATTERN.match(trace_id):
        raise SourceFieldError(f"trace_id 不合法：{trace_id!r}")
    return trace_id


@dataclass(frozen=True)
class Source:
    """一次调用或一个客户端的来源身份。"""

    system: str
    module: str
    user: str

    def __post_init__(self) -> None:
        validate_system(self.system)
        validate_module(self.module)
        validate_user(self.user)

    def headers(
        self,
        *,
        trace_id: str | None = None,
        conversation_id: str | None = None,
        sdk_version: str | None = None,
    ) -> dict[str, str]:
        out = {
            HEADER_SYSTEM: self.system,
            HEADER_MODULE: self.module,
            HEADER_USER: self.user,
        }
        tid = trace_id or new_trace_id()
        validate_trace_id(tid)
        out[HEADER_TRACE] = tid
        if conversation_id:
            out[HEADER_CONVERSATION] = conversation_id
        if sdk_version:
            out[HEADER_SDK] = sdk_version
        return out
