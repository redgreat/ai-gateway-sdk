# ai-gateway-sdk

企业 AI 网关调用 SDK（Python / Java），归属 AI 网关系统维护。

| 目录 | 内容 | 状态 |
| --- | --- | --- |
| `python/` | `ai-gateway-sdk`（导入名 `ai_gateway`），基于官方 `openai` Python SDK 封装 | v0.1 已实现（22 测试通过） |
| `java/` | `com.lunz:ai-gateway-sdk`，基于官方 `openai-java` 封装 | 待建 |

设计与约定见网关仓 `../ai-gateway-api/docs/Python公共包与SDK规划.md` §5；来源字段协议见 `../ai-gateway-api/docs/gateway-review/spec/req9.html`。

## 规则

- 协议只跟随网关：`X-GW-*` 请求头、错误码、`X-Request-Id`；网关改协议必须同步本仓并加契约测试。
- Python 与 Java 同一主版本号同步发布，SemVer。
- SDK 不记录、不缓存 API Key 与请求正文。
- 提交说明中文：`feat|fix|docs|refactor|chore: 摘要`。
