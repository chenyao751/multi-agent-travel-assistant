# 🤖 多智能体旅行客服系统

[![Python](https://img.shields.io/badge/Python-3.12-blue.svg)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Latest-green.svg)](https://github.com/langchain-ai/langgraph)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

基于 LangGraph 的多智能体协作旅行客服系统，集成航班查询、酒店搜索、路线规划等 25+ 个工具，支持用户以自然语言完成复杂的旅行查询任务。

---

## ✨ 核心特性

### 🧠 本地微调模型
- **QLoRA 微调**：在本地 RTX 4060 (8GB VRAM) 上微调 Qwen-1.5B 模型
- **多任务学习**：同时完成 Guardrail（安全审查）和意图分类
- **高性能**：准确率 98.67%，推理延迟 <100ms
- **微服务架构**：FastAPI 独立部署，环境完全隔离

### 🛠️ 智能工具编排
- **动态工具绑定**：根据用户意图动态选择工具子集（25 个工具 → 5-10 个）
- **数据清洗中间件**：对第三方 API 返回数据进行裁剪，单次调用从 ~7,000 tokens 降至 ~150 tokens（减少 97.9%）
- **早停机制**：防止工具调用死循环，自动中断重复调用（≥3 次）
- **工具治理**：Prompt Engineering + 计数器，实现工具调用的双重约束

### 💰 成本优化
- **Token 压缩**：单次查询从 ~7,000 tokens → ~150 tokens
- **成本暴降**：10 个问题的总成本从 $2.5 → $0.05（减少 98%）
- **智能缓存**：本地分类器替代云端 API，降低调用成本

### 🔒 安全与鲁棒性
- **Guardrail 层**：本地微调模型实时拦截恶意攻击（提示词注入、越狱）
- **Context Slicing**：解决训练推理不一致（Train-Serving Skew），追问误判率 <1%
- **Rule-Model Hybrid**：正则表达式兜底，提升系统鲁棒性

---

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                         用户输入                              │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│              上下文管理（Context Slicing）                     │
│          只提取上一轮用户 Query，限制 <100 tokens              │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│          本地分类器微服务（FastAPI）                           │
│   • Guardrail（安全审查）: safe/unsafe                        │
│   • Intent Classification: flight/hotel/map/other             │
│   • 准确率: 98.67% | 延迟: <100ms                            │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│              动态工具绑定（Tool Filter）                       │
│   • flight_query    → 10 个航班工具                          │
│   • hotel_search    → 5 个酒店工具                           │
│   • map_navigation  → 10 个地图工具                          │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│          LangGraph 多智能体编排（Primary Assistant）          │
│   • GPT-4o 主模型                                            │
│   • System Prompt 工具调用约束                               │
│   • 早停机制（工具调用计数器）                                 │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│          工具调用层（ToolNode + Data Sanitizer）              │
│   • Aviation MCP: 航班查询、天气、飞行幸福指数                 │
│   • RollingGo MCP: 酒店搜索、房型价格                         │
│   • 高德地图 REST API: POI 搜索、路线规划                     │
│   • 数据清洗: HTML 移除、字段裁剪、数量限制                     │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                     用户友好的回复                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 📦 技术栈

### 核心框架
- **LangGraph**: 多智能体编排框架
- **LangChain**: Agent 工具链与 Prompt 管理
- **FastAPI**: 本地分类器微服务
- **Poetry**: Python 依赖管理

### 模型与微调
- **OpenAI GPT-4o**: 主 Agent 模型
- **Qwen-1.5B**: 本地微调分类器
- **QLoRA + Unsloth**: 高效微调框架
- **PyTorch + CUDA**: 深度学习基础设施

### 第三方服务
- **Aviation MCP**: 航班实时数据（携程 API）
- **RollingGo MCP**: 酒店搜索（去哪儿 API）
- **高德地图 REST API**: POI 搜索、路线规划

---

## 🚀 快速开始

### 前置要求

- Python 3.12+
- Poetry 1.5+
- CUDA 11.8+ (用于本地模型微调，可选)
- OpenAI API Key
- 高德地图 API Key

### 1. 克隆项目

```bash
git clone <repository-url>
cd langgraph_multi-agent-rag-customer-support-main
```

### 2. 安装依赖

```bash
# 安装主系统依赖
poetry install

# 激活虚拟环境
poetry shell
```

### 3. 配置环境变量

创建 `.env` 文件并填入以下配置：

```env
# OpenAI API
OPENAI_API_KEY=your_openai_api_key

# 高德地图 API
AMAP_API_KEY=your_amap_api_key

# MCP 服务配置
AVIATION_MCP_BASE_URL=http://localhost:3000
AVIATION_MCP_API_KEY=your_aviation_key

ROLLINGGO_MCP_BASE_URL=http://localhost:3001
ROLLINGGO_MCP_API_KEY=your_rollinggo_key

# 本地分类器配置
USE_LOCAL_CLASSIFIER=true  # 设为 false 使用云端分类
LOCAL_CLASSIFIER_URL=http://127.0.0.1:8001/classify

# LangSmith 追踪（可选）
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your_langsmith_key
LANGCHAIN_PROJECT=travel-assistant
```

### 4. 启动本地分类器（可选）

如果使用本地微调模型：

```bash
# 切换到分类器目录
cd "D:\python project\DLora微调模型"

# 激活分类器环境
conda activate classifier_env

# 启动服务
python classifier_service.py
```

分类器将在 `http://127.0.0.1:8001` 启动。

### 5. 启动主系统

```bash
# 返回项目根目录
cd langgraph_multi-agent-rag-customer-support-main

# 启动交互式客服
poetry run python customer_support_chat/app/main.py
```

---

## 💡 使用示例

### 航班查询

```
User: 明天北京到上海的航班