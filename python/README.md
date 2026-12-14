# ai-gateway-sdk（Python）

业务系统与智能体调用企业 AI 网关的 Python SDK。基于官方 `openai` SDK 子类化，**写法和官方完全一致**，额外负责：

- 来源字段自动携带：`X-GW-System` / `X-GW-Module` / `X-GW-User` / `X-GW-Trace-Id` / `X-GW-Sdk-Version`
- `scope()` 上下文（contextvars）：web 服务里按请求覆盖使用人，协程/线程安全
- 来源字段本地校验（不出网就报错）与网关正则同源
- 网关错误码映射为 typed 异常（同时仍是 `openai.APIStatusError`，存量 `except openai.APIError` 兼容）
- `X-GW-Trace-Id` 每请求自动生成；显式传入的 trace 在 SDK 重试间稳定

## 安装

```bash
pip install ai-gateway-sdk            # 一期：按 git 标签安装
# LangChain 集成：pip install ai-gateway-sdk[langchain]
```

要求 Python ≥ 3.10。注意 openai 3.x 底层是 `httpx2`（httpx 的 fork），SDK 类型注解跟随。

## 快速开始

```python
from ai_gateway import AIGateway

client = AIGateway(
    base_url="https://gw.example.com/api/v1",
    api_key="gw-xxx",
    system="sales_crm",        # 系统编码，本地校验格式
    module="contract_summary", # 模块（默认必填）
    user="zhangsan",           # 默认使用人
)

resp = client.chat.completions.create(
    model="gpt-5.2",           # 网关别名
    messages=[{"role": "user", "content": "你好"}],
)
```

异步用 `AsyncAIGateway`，接口与 `openai.AsyncOpenAI` 一致。流式、embeddings、responses、`with_raw_response` 等全部沿用官方用法。

## 按请求覆盖来源字段

两种方式，优先级：`extra_headers` > `scope()` > 客户端默认值。

```python
from ai_gateway import scope, source_headers

# 方式一：web 服务在请求入口框定，作用域内所有调用自动生效
with scope(user="lisi", trace_id="biz-123"):
    client.chat.completions.create(...)

# 方式二：单次调用显式传
client.chat.completions.create(
    ...,
    extra_headers=source_headers(user="lisi", conversation_id="conv-1"),
)
```

## 错误处理

```python
from ai_gateway import RateLimited, Killed, GatewayError

try:
    client.chat.completions.create(...)
except RateLimited as exc:
    exc.retry_after   # 网关给的秒数（来自 details）
    exc.layer         # 命中的是哪层限额
except Killed:
    ...               # 一键关停生效中，不要无脑重试
except GatewayError as exc:
    exc.code          # 按 code 判断，不看 message
    exc.request_id    # 排障凭据，与网关调用日志对应
```

成功响应的 `request_id` 用 `with_raw_response` 取：

```python
raw = client.chat.completions.with_raw_response.create(...)
rid = raw.headers["x-request-id"]
```

## LangChain

```python
from ai_gateway.langchain import gateway_chat_model

llm = gateway_chat_model(
    base_url="https://gw.example.com/api/v1",
    api_key="gw-xxx",
    system="sales_crm", module="contract_summary", user="zhangsan",
    model="gpt-5.2",
)
```

## 注意

- 自动生成 trace_id 在 SDK 内部重试的各次尝试间**可能不同**（每次尝试是独立的网关调用）；需要跨重试稳定的业务追踪号时用 `scope(trace_id=...)` 或 `extra_headers` 显式传。
- 个人工具（Codex/WorkBuddy 等）不需要本 SDK：配网关地址 + 个人 Key 即可。

## 本地开发

```bash
uv sync --extra dev
uv run pytest
uv run ruff check src tests
```
