from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import tools_condition

from customer_support_chat.app.core.state import State
from customer_support_chat.app.services.utils import create_tool_node_with_fallback
from customer_support_chat.app.services.assistants.primary_assistant import (
    primary_assistant,
    primary_assistant_tools,
)

builder = StateGraph(State)

builder.add_node("primary_assistant", primary_assistant)
builder.add_node(
    "primary_assistant_tools",
    create_tool_node_with_fallback(primary_assistant_tools),
)

builder.add_edge(START, "primary_assistant")
builder.add_conditional_edges(
    "primary_assistant",
    tools_condition,
    {"tools": "primary_assistant_tools", END: END},
)
builder.add_edge("primary_assistant_tools", "primary_assistant")

multi_agentic_graph = builder.compile(checkpointer=MemorySaver())
