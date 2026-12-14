"""ai-gateway-sdk 测试：来源字段注入、本地校验、错误映射、trace 行为。

openai 3.x 底层是 httpx2（不是 httpx），测试用 httpx2.MockTransport 注入，
不依赖 respx 的猴子补丁。
"""

from __future__ import annotations

import json
from collections.abc import Callable

import httpx2
import openai
import pytest

from ai_gateway import (
    AIGateway,
    AsyncAIGateway,
    GatewayError,
    Killed,
    ModelNotPublished,
    NoAvailableUpstream,
    RateLimited,
    SourceFieldError,
    SourceFieldRequired,
    source_headers,
)

BASE = "https://gw.test/api/v1"

CHAT_OK = {
    "id": "chatcmpl-1",
    "object": "chat.completion",
    "created": 1,
    "model": "gpt-5.2",
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "hi"},
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
}


def json_response(status: int, payload: dict, headers: dict[str, str] | None = None) -> httpx2.Response:
    return httpx2.Response(status, json=payload, headers=headers or {})


def make_sync(handler: Callable[[httpx2.Request], httpx2.Response]) -> AIGateway:
    return AIGateway(
        base_url=BASE,
        api_key="gw-test",
        system="sales_crm",
        module="contract",
        user="zhangsan",
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
    )


def make_async(handler: Callable[[httpx2.Request], httpx2.Response]) -> AsyncAIGateway:
    return AsyncAIGateway(
        base_url=BASE,
        api_key="gw-test",
        system="sales_crm",
        module="contract",
        user="zhangsan",
        max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )


def chat_handler(captured: list[httpx2.Request], payload: dict | None = None, status: int = 200):
    def handler(request: httpx2.Request) -> httpx2.Response:
        captured.append(request)
        return json_response(status, payload if payload is not None else CHAT_OK)

    return handler


def chat_payload(client, extra_headers: dict | None = None):
    kwargs = {"model": "gpt-5.2", "messages": [{"role": "user", "content": "hi"}]}
    if extra_headers:
        kwargs["extra_headers"] = extra_headers
    return client.chat.completions.create(**kwargs)


class TestSourceValidation:
    def test_bad_system_rejected_locally(self) -> None:
        with pytest.raises(SourceFieldError):
            make_sync(chat_handler([])) if False else AIGateway(
                base_url=BASE, api_key="k", system="BAD SYS", module="m", user="u"
            )

    def test_bad_user_rejected_locally(self) -> None:
        with pytest.raises(SourceFieldError):
            AIGateway(base_url=BASE, api_key="k", system="ok_sys", module="m", user="bad user!")

    def test_source_headers_validation(self) -> None:
        with pytest.raises(SourceFieldError):
            source_headers(user="bad user!")
        headers = source_headers(user="lisi", trace_id="biz-1")
        assert headers["X-GW-User"] == "lisi"
        assert headers["X-GW-Trace-Id"] == "biz-1"


class TestHeaderInjection:
    def test_default_headers_sent(self) -> None:
        captured: list[httpx2.Request] = []
        client = make_sync(chat_handler(captured))
        resp = chat_payload(client)
        assert resp.choices[0].message.content == "hi"
        sent = captured[0].headers
        assert sent["x-gw-system"] == "sales_crm"
        assert sent["x-gw-module"] == "contract"
        assert sent["x-gw-user"] == "zhangsan"
        assert sent["x-gw-sdk-version"].startswith("ai-gateway-sdk-python/")
        assert sent["x-gw-trace-id"]
        assert sent["authorization"] == "Bearer gw-test"

    def test_trace_id_unique_per_request(self) -> None:
        captured: list[httpx2.Request] = []
        client = make_sync(chat_handler(captured))
        chat_payload(client)
        chat_payload(client)
        assert captured[0].headers["x-gw-trace-id"] != captured[1].headers["x-gw-trace-id"]

    def test_explicit_trace_id_wins(self) -> None:
        captured: list[httpx2.Request] = []
        client = make_sync(chat_handler(captured))
        chat_payload(client, extra_headers=source_headers(trace_id="biz-fixed-1", user="lisi"))
        sent = captured[0].headers
        assert sent["x-gw-trace-id"] == "biz-fixed-1"
        assert sent["x-gw-user"] == "lisi"


class TestErrorMapping:
    def erroring_client(self, status: int, payload: dict) -> AIGateway:
        return make_sync(chat_handler([], payload=payload, status=status))

    def test_rate_limited_typed(self) -> None:
        def handler(request: httpx2.Request) -> httpx2.Response:
            return json_response(
                429,
                {
                    "error": {
                        "code": "RATE_LIMITED",
                        "message": "超限",
                        "details": {"retry_after": 3, "layer": "system"},
                    }
                },
                headers={"X-Request-Id": "req-1"},
            )

        client = make_sync(handler)
        with pytest.raises(RateLimited) as exc_info:
            chat_payload(client)
        exc = exc_info.value
        assert exc.code == "RATE_LIMITED"
        assert exc.retry_after == 3.0
        assert exc.layer == "system"
        assert exc.request_id == "req-1"
        assert isinstance(exc, openai.APIStatusError)

    def test_killed_typed(self) -> None:
        client = self.erroring_client(503, {"error": {"code": "KILLED", "message": "已关停", "details": {}}})
        with pytest.raises(Killed):
            chat_payload(client)

    def test_model_not_published(self) -> None:
        client = self.erroring_client(404, {"error": {"code": "MODEL_NOT_PUBLISHED", "message": "x", "details": {}}})
        with pytest.raises(ModelNotPublished):
            chat_payload(client)

    def test_unknown_code_falls_to_base(self) -> None:
        client = self.erroring_client(500, {"error": {"code": "SOME_FUTURE_CODE", "message": "x", "details": {}}})
        with pytest.raises(GatewayError) as exc_info:
            chat_payload(client)
        assert type(exc_info.value) is GatewayError
        assert exc_info.value.code == "SOME_FUTURE_CODE"

    def test_openai_format_error_falls_back(self) -> None:
        client = self.erroring_client(400, {"error": {"message": "bad request", "type": "invalid_request_error"}})
        with pytest.raises(openai.BadRequestError):
            chat_payload(client)

    def test_flat_format_tolerated(self) -> None:
        # 非封套的扁平格式也容忍（防御未来网关/中间件变体）
        client = self.erroring_client(503, {"code": "KILLED", "message": "x", "details": {}})
        with pytest.raises(Killed):
            chat_payload(client)

    def test_source_field_missing_details(self) -> None:
        client = self.erroring_client(
            400, {"error": {"code": "SOURCE_FIELD_REQUIRED", "message": "缺字段", "details": {"missing": ["user"]}}}
        )
        with pytest.raises(SourceFieldRequired) as exc_info:
            chat_payload(client)
        assert exc_info.value.missing == ["user"]


class TestAsync:
    async def test_async_call(self) -> None:
        captured: list[httpx2.Request] = []
        client = make_async(chat_handler(captured))
        resp = await client.chat.completions.create(model="gpt-5.2", messages=[{"role": "user", "content": "hi"}])
        assert resp.choices[0].message.content == "hi"
        assert captured[0].headers["x-gw-system"] == "sales_crm"
        await client.close()

    async def test_async_error_mapping(self) -> None:
        client = make_async(
            chat_handler(
                [], payload={"error": {"code": "NO_AVAILABLE_UPSTREAM", "message": "x", "details": {}}}, status=503
            )
        )
        with pytest.raises(NoAvailableUpstream):
            await client.chat.completions.create(model="m", messages=[{"role": "user", "content": "x"}])
        await client.close()

    async def test_async_streaming(self) -> None:
        """SSE 流式：逐 chunk 解析不报错即通过。"""

        def handler(request: httpx2.Request) -> httpx2.Response:
            lines = [
                'data: {"id":"c1","object":"chat.completion.chunk","created":1,"model":"m","choices":[{"index":0,"delta":{"role":"assistant","content":"he"},"finish_reason":null}]}',
                'data: {"id":"c1","object":"chat.completion.chunk","created":1,"model":"m","choices":[{"index":0,"delta":{"content":"llo"},"finish_reason":null}]}',
                'data: {"id":"c1","object":"chat.completion.chunk","created":1,"model":"m","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}',
                "data: [DONE]",
                "",
            ]
            return httpx2.Response(
                200, content="\n\n".join(lines).encode(), headers={"content-type": "text/event-stream"}
            )

        client = make_async(handler)
        stream = await client.chat.completions.create(
            model="m", messages=[{"role": "user", "content": "x"}], stream=True
        )
        chunks = [chunk async for chunk in stream]
        text = "".join(c.choices[0].delta.content or "" for c in chunks)
        assert text == "hello"
        await client.close()


class TestRequestIdFromSuccess:
    def test_raw_response_exposes_request_id(self) -> None:
        def handler(request: httpx2.Request) -> httpx2.Response:
            return json_response(200, CHAT_OK, headers={"X-Request-Id": "req-success-1"})

        client = make_sync(handler)
        raw = client.chat.completions.with_raw_response.create(model="m", messages=[{"role": "user", "content": "x"}])
        assert raw.headers["x-request-id"] == "req-success-1"
        assert json.loads(raw.content)["id"] == "chatcmpl-1"


class TestScope:
    def test_scope_overrides_user(self) -> None:
        from ai_gateway import scope

        captured: list[httpx2.Request] = []
        client = make_sync(chat_handler(captured))
        with scope(user="lisi", trace_id="biz-scoped-1"):
            chat_payload(client)
        sent = captured[0].headers
        assert sent["x-gw-user"] == "lisi"
        assert sent["x-gw-trace-id"] == "biz-scoped-1"
        # module 未覆盖，仍是客户端默认
        assert sent["x-gw-module"] == "contract"

    def test_explicit_extra_headers_beat_scope(self) -> None:
        from ai_gateway import scope

        captured: list[httpx2.Request] = []
        client = make_sync(chat_handler(captured))
        with scope(user="scoped_user"):
            chat_payload(client, extra_headers=source_headers(user="explicit_user"))
        assert captured[0].headers["x-gw-user"] == "explicit_user"

    def test_outside_scope_uses_defaults(self) -> None:
        captured: list[httpx2.Request] = []
        client = make_sync(chat_handler(captured))
        chat_payload(client)
        assert captured[0].headers["x-gw-user"] == "zhangsan"

    def test_nested_scope_inner_wins(self) -> None:
        from ai_gateway import scope

        captured: list[httpx2.Request] = []
        client = make_sync(chat_handler(captured))
        with scope(user="outer"), scope(user="inner"):
            chat_payload(client)
        assert captured[0].headers["x-gw-user"] == "inner"

    async def test_scope_in_async_context(self) -> None:
        from ai_gateway import scope

        captured: list[httpx2.Request] = []
        client = make_async(chat_handler(captured))
        with scope(user="async_user"):
            await client.chat.completions.create(model="m", messages=[{"role": "user", "content": "x"}])
        assert captured[0].headers["x-gw-user"] == "async_user"
        await client.close()

    def test_scope_validation(self) -> None:
        from ai_gateway import scope

        with pytest.raises(SourceFieldError), scope(user="bad user!"):
            pass
