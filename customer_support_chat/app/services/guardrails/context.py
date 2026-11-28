"""上下文提取与拼接，用于追问处理

供 Guardrail 和未来的本地分类器使用。拼接格式固定，训练数据必须与此一致。
"""

from typing import Optional, List
from langchain_core.messages import HumanMessage, AIMessage, AnyMessage


def extract_recent_context(messages: List[AnyMessage], turns: int = 1) -> Optional[str]:
    """从消息历史中提取最近 N 轮的用户-助手对话，用于追问补全。

    Args:
        messages: LangGraph state 里的消息列表
        turns: 提取最近几轮对话，默认 1 轮

    Returns:
        拼接好的上下文文本，格式：
        "上一轮：用户问"xxx"，助手返回了yyy"
        如果没有历史或历史不足，返回 None
    """
    if not messages or len(messages) < 2:
        return None

    # 只保留用户消息和助手的文本回复（跳过带 tool_calls 的中间步骤）
    visible = []
    for msg in messages:
        if isinstance(msg, HumanMessage):
            visible.append(("user", msg.content))
        elif isinstance(msg, AIMessage) and not msg.tool_calls and msg.content:
            # 截断过长的助手回复（避免拼接后超出模型窗口）
            content = msg.content[:200] if len(msg.content) > 200 else msg.content
            visible.append(("assistant", content))

    if len(visible) < 2:
        return None

    # 提取最近 N 轮（一轮 = 一个用户消息 + 一个助手回复）
    recent_pairs = []
    i = len(visible) - 1
    while i >= 1 and len(recent_pairs) < turns:
        if visible[i][0] == "assistant" and visible[i - 1][0] == "user":
            recent_pairs.append((visible[i - 1][1], visible[i][1]))
            i -= 2
        else:
            i -= 1

    if not recent_pairs:
        return None

    # 拼接成指定格式（最老的在前）
    recent_pairs.reverse()
    lines = []
    for user_msg, assistant_msg in recent_pairs:
        lines.append(f'上一轮：用户问"{user_msg}"，助手返回了{assistant_msg}')

    return "\n".join(lines)


def rewrite_query_with_context(user_input: str, messages: List[AnyMessage]) -> str:
    """拼接上下文和当前输入，供 Guardrail 或分类器使用。

    Args:
        user_input: 用户当前输入
        messages: LangGraph state 里的消息历史

    Returns:
        拼接后的完整输入，格式：
        "上一轮：用户问"xxx"，助手返回了yyy
        当前：zzz"

        如果没有历史，直接返回原始输入。
    """
    context = extract_recent_context(messages, turns=1)
    if context:
        return f"{context}\n当前：{user_input}"
    return user_input
