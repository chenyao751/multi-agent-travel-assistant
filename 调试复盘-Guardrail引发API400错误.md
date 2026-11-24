# 调试复盘：Guardrail 节点引发工具调用 API 400 错误

## 一句话结论

图里 `fetch_user_info` 有两条出边：一条直连 `primary_assistant`，另一条经过 `guardrail_check` 再到 `primary_assistant`。
结果每轮对话里 `primary_assistant` 被触发两次。第二次触发时，上一次产生的 `tool_calls` 还没有对应的 `ToolMessage`，
发给模型 API 的消息序列不合法，返回 400。

> 注意：我最初的解释是"业务流和审查流共用消息队列，状态被污染"，这个说法**不准确**，面试时不要用。
> guardrail 节点当时返回的是空 messages，并没有往状态里写任何东西。下文说明我是怎么发现这一点的。

## 现象

- 不涉及工具的对话正常（"你好，你能做什么"）。
- 只要模型发出 `tool_calls`（比如查航班），就报错：
  `An assistant message with 'tool_calls' must be followed by tool messages responding to each 'tool_call_id'`
- 换过几家中转和模型（Claude 中转、DeepSeek、gpt-4o），报错措辞不同，但都出现在工具调用环节。
- 把 guardrail 从图里去掉后，同一个中转站、同一个模型，工具调用立刻正常。

## 走过的弯路（都被证伪）

| 假设 | 做法 | 结果 |
|---|---|---|
| 中转站不兼容工具调用 | 换多家中转和模型 | 都报类似错误；去掉 guardrail 后同一家恢复正常，说明不是中转站问题 |
| 流式输出导致消息顺序错 | `stream` 改成 `invoke` | 无变化 |
| guardrail 调 LLM 时带了带 tool_calls 的历史 | 改成只传一段纯文本、独立调用 | 无变化 |
| guardrail 节点污染了 state | 让节点返回 `{}` | 无变化 |

前三个改动都在节点内部，没有动图的边，所以都没用。这一点是事后才看明白的。

## 补充：另一个同期发现的独立问题

早期一次报错 `Last message is not an AIMessage`，真正原因是 `QdrantClient` 新版本去掉了 `.search()`，
工具抛异常后消息序列不完整。改成 `query_points()` 后，工具能返回数据了（`vectordb.py` 的 `search` 方法），
但同一个 `Last message is not an AIMessage` 报错在下一次运行中仍然出现。
所以它是一个真实的 bug，但不是这个报错的主因，主因是下文的重复边。我没有证据证明所有早期报错都是同一个原因，只有 gpt-4o 那一组日志是完整的。

## 我加了哪些调试代码，各自的作用

目标：看清"每次调用模型时，消息列表里到底有什么"，以及"节点之间的执行顺序"。

| 位置 | 加了什么 | 回答的问题 |
|---|---|---|
| `Assistant.__call__`（assistant_base.py） | 进入时打印消息总数，并逐条打印类型、`tool_calls` 的 id、`ToolMessage` 对应的 id（日志前缀 🤖） | 模型被调用时，输入序列是否合法 |
| `route_primary_assistant`（graph.py） | 打印 `tools_condition` 返回值、被调用的工具名和 id、路由去向（前缀 🔀） | 条件边是不是走对了 |
| `wrapped_tool_node`（utils.py） | 工具节点开始时打印消息数和 `tool_calls` id，结束时打印返回的 `ToolMessage` id（前缀 🔧） | 工具有没有执行，`ToolMessage` 有没有生成 |
| `debug_after_tools`（graph.py） | 在工具节点和助手节点之间插入一个只打印状态的节点（前缀 🐛） | 工具执行后、模型再次被调用前，状态里有没有 `ToolMessage` |
| `handle_tool_error`（utils.py） | 工具抛异常时打印错误和对应的 `tool_call_id` | 是不是工具异常导致 `ToolMessage` 缺失 |

这些代码已在清理改动中移除。移除前的版本在 git 提交 `1a33860` 里，
可用 `git show 1a33860:customer_support_chat/app/graph.py` 查看。
guardrail 还在图里的那个版本，我没有核对 git 历史里是否保留，下面引用的日志摘自当时的终端输出。


## 关键证据（按发现顺序）

**证据 1：工具确实执行了，`ToolMessage` 也生成了。** `wrapped_tool_node` 的日志显示：

```
🔧 Processing 1 tool_calls: ['call_t6yJINj...']
🔧 ToolNode returned 1 messages
🔧 Returned ToolMessage for tool_call_id: call_t6yJINj...
```

这否定了"工具异常导致 `ToolMessage` 缺失"的猜想。

**证据 2（决定性）：模型节点和工具节点在同一毫秒被触发。**

```
16:04:07,857 - 🤖 Assistant called with 2 messages
16:04:07,857 - 🔧 ToolNode executing with 2 messages
16:04:07,857 - 🤖   Message 0: HumanMessage
16:04:07,857 - 🔧 Processing 1 tool_calls: [...]
16:04:07,857 - 🤖   Message 1: AIMessage with tool_calls [...]
```

正常串行流程里，工具节点执行完才会再次调用模型，模型的输入应该是 3 条（含 `ToolMessage`）。
这里模型被调用时输入只有 2 条，而且时间和工具节点重合，说明有**另一条路径**在工具执行期间把模型节点又触发了一次。
`🤖` 日志逐条打印消息的作用就在这里：它让我看到第二次调用的输入里缺 `ToolMessage`。

**证据 3：guardrail 的日志夹在中间。** 路由到工具节点 3 秒后才出现
`✅ Input passed safety and relevance checks`，紧接着模型节点被再次调用。
说明 guardrail 节点是并行的另一条分支，它跑完后触发了 `primary_assistant`。

**证据 4：对照实验。** 把 `fetch_user_info → guardrail_check` 这条边注释掉，只保留直连边：

```
🐛 After tools, state has 3 messages: Human, AI(tool_calls), ToolMessage
🤖 Assistant called with 3 messages  → 返回正常回答
```

同样的中转站、同样的模型，问题消失。

## 根因

```
START → fetch_user_info ─┬──────────────────────────→ primary_assistant   (边 A)
                         └→ guardrail_check ────────→ primary_assistant   (边 B)
```

两条路径长度不同（A 一跳，B 两跳），所以 `primary_assistant` 会在两个不同的执行步里各被触发一次。
LangGraph 按"超步"推进：同一步里被触发的节点并行执行，步结束时才统一写入状态。

- 第 2 步：`primary_assistant`（来自边 A）和 `guardrail_check` 并行执行。前者几秒内返回 `tool_calls`，
  后者要调两次 LLM，更慢。这一步要等两者都结束才算完。
- 第 3 步：`primary_assistant_tools`（A 路径的后续）和 `primary_assistant`（B 路径，guardrail 之后）**同时**被触发。
  第二次 `primary_assistant` 读到的状态是 `[Human, AI(tool_calls)]`，工具节点产生的 `ToolMessage` 要到第 3 步结束才写入。

模型 API 要求 `tool_calls` 后必须紧跟对应的 `ToolMessage`，所以返回 400。

这个解释和日志吻合：证据 2 里两个节点在同一毫秒启动，证据 3 里间隔约 3 秒（等 guardrail 的两次 LLM 调用）。
但它来自我对 LangGraph 执行模型的理解，没有对照源码逐行核实。面试前建议看一下 LangGraph 文档里关于超步（Pregel）的说明。

这也解释了：
- 为什么不涉及工具的对话没问题（没有 `tool_calls`，序列怎样都合法）；
- 为什么在 guardrail 节点内部做任何修改都没用（问题在图的边，不在节点）；
- 为什么换中转站和模型都一样。

## 修复与设计取舍

把 guardrail 从图里移出，作为进入图之前的前置检查（`guardrails/check.py` 里的 `check_guardrails`）。
命令行入口和 Web 入口（经 `chat_service`）现在调用同一个函数。

采用这个方案而不是"只删除重复的那条边"，理由是：
- guardrail 只需要用户原始输入，不依赖图状态；
- 被拒绝的请求不用进入图，省一次图执行；
- 与业务图解耦，后续可单独换成本地小模型。

代价：guardrail 只检查用户输入，不能检查模型输出。
另外，我在第一次把 guardrail 移出图时只改了命令行入口，Web 入口当时没有安全检查，是后来清理时才补上的。

## 面试时可以这样讲

1. 现象：加入 guardrail 后，工具调用报 400，换模型和中转都一样。
2. 一开始怀疑 API 兼容性，改了流式和调用方式，都没用。
3. 加日志逐条打印每次模型调用的输入，发现模型节点与工具节点同一毫秒触发，且输入缺 `ToolMessage`。
4. 倒推出图里有两条路径汇入同一个节点，用"注释掉一条边"做对照实验确认。
5. 反思：我最初把原因归结为"状态污染"，日志不支持这个说法，后来修正了。

## 如果被追问

- **"为什么不在节点里修？"** 问题在边，不在节点。
- **"怎么验证的？"** 日志时间戳 + 对照实验，不是凭猜测。
- **"如果要保留图内 guardrail 呢？"** 让 guardrail 成为 `fetch_user_info` 到 `primary_assistant` 之间的串行节点，
  由条件边决定放行或结束，不要并行两条边。我没有实际测试过这个方案。
