"""LangChain 集成：一行拿到接好网关的 ChatOpenAI。

    from ai_gateway.langchain import gateway_chat_model

    llm = gateway_chat_model(
        base_url="https://gw.example.com/api/v1",
        api_key="gw-xxx",
        system="sales_crm",
        module="contract_summary",
        user="zhangsan",
        model="gpt-5.2",
    )

需要 extra：pip install ai-gateway-sdk[langchain]
"""

from __future__ import annotations

from typing import Any

from ai_gateway.source import Source


def gateway_chat_model(
    *,
    base_url: str,
    api_key: str,
    system: str,
    module: str,
    user: str,
    model: str,
    trace_id: str | None = None,
    **kwargs: Any,
) -> Any:
    """构造绑定网关来源字段的 langchain ChatOpenAI。"""
    try:
        from langchain_openai import ChatOpenAI
    except ImportError as exc:  # pragma: no cover
        raise ImportError("需要 langchain-openai：pip install ai-gateway-sdk[langchain]") from exc

    source = Source(system=system, module=module, user=user)
    headers = source.headers(sdk_version="ai-gateway-sdk-python+langchain")
    if trace_id:
        headers["X-GW-Trace-Id"] = trace_id
    return ChatOpenAI(
        base_url=base_url,
        api_key=api_key,
        model=model,
        default_headers=headers,
        **kwargs,
    )
