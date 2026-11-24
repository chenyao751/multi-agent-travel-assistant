# 旅行助手：基于 LangGraph 的实时数据查询 Agent

## 项目简介

一个用 Python、LangChain 和 LangGraph 构建的对话式旅行助手，通过工具调用接入三类实时数据源，并用 RAG 回答公司政策问题。

本项目 fork 自 [ro-anderson/multi-agent-rag-customer-support](https://github.com/ro-anderson/multi-agent-rag-customer-support)，
在原项目基础上做了较大改造：原有基于旧 SQLite 演示数据的航班、酒店、租车、行程预订功能，以及人工审核、电商、表单、博客等子助手已移除，
替换为实时数据查询。

## 功能

| 能力 | 数据来源 | 工具 |
|---|---|---|
| 航班 | Aviation MCP（飞常准） | 直飞航班、按航班号、票价、中转方案、舒适度、机场天气、飞机实时位置、日期 |
| 酒店 | RollingGo 酒店 MCP | 搜索、详情、设施与政策、特色标签；返回预订跳转链接 |
| 地点与路线 | 高德地图 Web 服务 API | 地理编码、逆地理编码、关键词与周边搜索、步行、骑行、驾车、公交路线、距离测量 |
| 公司政策 | Qdrant 向量库（FAQ，离线） | `lookup_policy` |
| 联网搜索 | DuckDuckGo | 通用网页搜索 |

助手是只读的：只提供查询，不做预订、改签或取消。酒店通过预订链接引导用户到 RollingGo 完成。

## 架构

```
用户输入
   │
   ▼
Guardrail 前置检查（越狱检测 + 相关性检查，只看用户原始文本）
   │ 通过
   ▼
LangGraph： primary_assistant ⇄ primary_assistant_tools   （MemorySaver 按 thread_id 保存对话）
```

- 图里只有一个主助手节点和一个工具节点，循环直到模型不再发出 `tool_calls`。
- Guardrail 放在图之外，原因见 [调试复盘](./调试复盘-Guardrail引发API400错误.md)。
- 命令行入口和 Web 入口都调用同一个 `check_guardrails`。

## 环境要求

- Python 3.12+，[Poetry](https://python-poetry.org/docs/#installation)
- Docker（运行 Qdrant，也可使用云端 Qdrant）
- 一个兼容 OpenAI 接口的大模型 API，需要支持工具调用和 embedding
- Aviation MCP、RollingGo MCP、高德 Web 服务的 API Key

## 运行

1. 在项目根目录创建 `.env`（已被 `.gitignore` 忽略，不要提交）：

```bash
# 大模型（需兼容 OpenAI 接口，支持工具调用）
OPENAI_API_KEY="your_key"
OPENAI_BASE_URL="https://your-endpoint/v1"
OPENAI_MODEL="your_model"

# Embedding（用于政策 FAQ 的向量化与检索）
EMBEDDING_API_KEY="your_key"
EMBEDDING_BASE_URL="https://your-endpoint/v1"

# Qdrant，默认 http://localhost:6333
# QDRANT_URL=""

AVIATION_MCP_API_KEY="your_key"
AVIATION_MCP_BASE_URL="https://ai.variflight.com/servers/aviation/mcp"
ROLLINGGO_MCP_API_KEY="your_key"
ROLLINGGO_MCP_BASE_URL="https://mcp.rollinggo.cn/mcp"
AMAP_API_KEY="your_key"
```

2. 安装依赖并启动向量库：

```bash
poetry install
docker compose up qdrant -d
```

3. 生成政策 FAQ 的向量（只需一次）：

```bash
poetry run python vectorizer/app/main.py
```

4. 启动：

```bash
# 命令行
poetry run python ./customer_support_chat/app/main.py

# Web 界面
poetry run uvicorn web_app.app.main:app --reload --host 0.0.0.0 --port 8000
```

## 目录

- `customer_support_chat/`：图、助手、工具、guardrail、MCP 与 REST 客户端
- `vectorizer/`：把政策 FAQ 写入 Qdrant
- `faq_extension/`：FAQ 的增量更新服务
- `web_app/`：FastAPI 网页界面
- `调试复盘-Guardrail引发API400错误.md`：一次排查记录

## 已知限制

- 对话历史保存在内存（`MemorySaver`），进程重启后丢失，也没有长度截断。
- Guardrail 只检查用户输入，且检查失败时默认放行。
- 对话中的"明天"等相对日期由模型调用 `get_today_date` 后自行换算。

## 致谢

原项目：https://github.com/ro-anderson/multi-agent-rag-customer-support
