from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import tools_condition
from collections import defaultdict

from customer_support_chat.app.core.state import State
from customer_support_chat.app.services.utils import create_tool_node_with_fallback
from customer_support_chat.app.services.assistants.primary_assistant import (
    primary_assistant_prompt,
    llm,
)
from customer_support_chat.app.services.assistants.tool_filter import get_tools_by_intent
from customer_support_chat.app.core.logger import logger
from langchain_core.messages import AIMessage, ToolMessage

# 工具调用计数器（全局）
tool_call_counter = defaultdict(lambda: defaultdict(int))

# 工具重复调用阈值
MAX_TOOL_CALL_COUNT = 3


def _get_tool_call_stats(state: State, thread_id: str) -> dict:
    """统计当前轮次中每个工具的调用次数（只统计最后一次用户消息后的工具调用）

    Args:
        state: 当前状态
        thread_id: 会话 ID

    Returns:
        工具调用统计字典 {tool_name: count}
    """
    tool_stats = defaultdict(int)
    messages = state.get("messages", [])

    # 从后往前找到最后一条用户消息的位置
    last_user_message_index = -1
    for i in range(len(messages) - 1, -1, -1):
        msg = messages[i]
        if hasattr(msg, 'type') and msg.type == 'human':
            last_user_message_index = i
            break

    # 只统计最后一条用户消息之后的工具调用
    if last_user_message_index >= 0:
        for message in messages[last_user_message_index + 1:]:
            if hasattr(message, "tool_calls") and message.tool_calls:
                for tool_call in message.tool_calls:
                    tool_name = tool_call.get("name")
                    if tool_name:
                        tool_stats[tool_name] += 1

    return tool_stats


def _check_tool_loop(state: State, thread_id: str) -> bool:
    """检测是否出现工具调用循环

    Args:
        state: 当前状态
        thread_id: 会话 ID

    Returns:
        True 表示检测到循环，应该中断
    """
    tool_stats = _get_tool_call_stats(state, thread_id)

    for tool_name, count in tool_stats.items():
        if count >= MAX_TOOL_CALL_COUNT:
            logger.warning(f"⚠️ 工具循环检测: {tool_name} 已被调用 {count} 次，超过阈值 {MAX_TOOL_CALL_COUNT}")
            return True

    return False


def call_primary_assistant(state: State):
    """调用主助手，根据 intent 动态绑定工具"""
    intent = state.get("intent", "unknown")

    # 检测工具调用循环
    thread_id = "default"  # 可以从 config 中获取
    if _check_tool_loop(state, thread_id):
        logger.error("❌ 检测到工具调用循环，中断执行")
        return {
            "messages": [
                AIMessage(content="抱歉，我无法找到相关信息。请尝试换一种方式描述您的需求。")
            ]
        }

    # 根据意图获取工具子集
    tools = get_tools_by_intent(intent)

    logger.info(f"主助手调用 - 意图: {intent}, 工具数量: {len(tools)}")

    # 动态绑定工具
    runnable = primary_assistant_prompt | llm.bind_tools(tools)

    # 调用模型
    response = runnable.invoke({"messages": state["messages"]})

    return {"messages": [response]}


def call_tools(state: State):
    """工具调用节点，根据 intent 动态选择工具"""
    intent = state.get("intent", "unknown")
    tools = get_tools_by_intent(intent)

    # 创建工具节点并调用
    tool_node = create_tool_node_with_fallback(tools)

    # tool_node 是一个 Runnable，使用 invoke 调用
    return tool_node.invoke(state)


builder = StateGraph(State)

builder.add_node("primary_assistant", call_primary_assistant)
builder.add_node("primary_assistant_tools", call_tools)

builder.add_edge(START, "primary_assistant")
builder.add_conditional_edges(
    "primary_assistant",
    tools_condition,
    {"tools": "primary_assistant_tools", END: END},
)
builder.add_edge("primary_assistant_tools", "primary_assistant")

multi_agentic_graph = builder.compile(checkpointer=MemorySaver())
