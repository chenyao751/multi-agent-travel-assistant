from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import tools_condition

from customer_support_chat.app.core.state import State
from customer_support_chat.app.services.utils import create_tool_node_with_fallback
from customer_support_chat.app.services.assistants.primary_assistant import (
    primary_assistant_prompt,
    llm,
)
from customer_support_chat.app.services.assistants.tool_filter import get_tools_by_intent
from customer_support_chat.app.core.logger import logger


def call_primary_assistant(state: State):
    """调用主助手，根据 intent 动态绑定工具"""
    intent = state.get("intent", "unknown")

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
