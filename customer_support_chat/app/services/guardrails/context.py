"""上下文提取与拼接，用于追问处理

供 Guardrail 和未来的本地分类器使用。拼接格式固定，训练数据必须与此一致。
"""

from typing import Optional, List
from langchain_core.messages import HumanMessage, AIMessage, AnyMessage


def extract_recent_context(messages: List[AnyMessage], turns: int = 1) -> Optional[str]:
    """从消息历史中提取最近 N 轮的用户问题，用于追问补全。

    **重要**：只提取用户消息，并根据问题类型添加占位符回复。
    这样做的原因：
    1. 意图分类只需要理解用户的主诉，不需要看业务数据（航班列表等）
    2. 避免助手长回复导致的上下文过长问题
    3. 与训练数据格式严格一致

    Args:
        messages: LangGraph state 里的消息列表（不包含当前这条用户输入）
        turns: 提取最近几轮对话，默认 1 轮

    Returns:
        拼接好的上下文文本，格式：
        "上一轮：用户问\"xxx\"，助手返回了航班列表"
        如果没有历史或历史不足，返回 None
    """
    if not messages:
        return None

    # 只保留用户消息
    user_messages = []
    for msg in messages:
        if isinstance(msg, HumanMessage):
            user_messages.append(msg.content)

    # 注意：由于 get_state() 获取的是执行前的状态，
    # user_messages 里最后一条就是"上一轮"的用户问题
    if len(user_messages) < 1:
        return None

    # 提取最近 N 轮的用户问题
    recent_queries = user_messages[-turns:]  # 最后 N 条

    if not recent_queries:
        return None

    # 根据问题类型推断助手回复摘要（与训练数据一致）
    def infer_response_summary(query: str) -> str:
        """根据用户问题推断助手回复类型"""
        q = query.lower()

        # 航班相关
        if any(w in q for w in ["航班", "机票", "飞机", "飞"]):
            return "航班列表"

        # 酒店相关
        if any(w in q for w in ["酒店", "宾馆", "住宿", "民宿", "房", "入住"]):
            return "酒店推荐"

        # 路线相关
        if any(w in q for w in ["怎么走", "路线", "怎么去", "到", "地铁", "公交", "打车", "导航"]):
            return "路线方案"

        # 默认
        return "相关信息"

    # 拼接成指定格式（与训练数据格式一致）
    lines = []
    for query in recent_queries:
        summary = infer_response_summary(query)
        lines.append(f'上一轮：用户问"{query}"，助手返回了{summary}')

    return "\n".join(lines)


def is_followup_query(user_input: str) -> bool:
    """判断用户输入是否是碎片化追问（需要上下文才能理解）

    碎片化追问的特征：
    - 短小（通常 < 10 字）
    - 包含指代词（那、这、它、呢）
    - 包含追问词（还有、有没有、多少、怎么样）
    - 不包含完整的实体信息（城市、日期等）

    Args:
        user_input: 用户当前输入

    Returns:
        True 表示是追问，需要拼接上下文
    """
    text = user_input.strip()

    # 长度判断：超过 15 字通常是完整问题
    if len(text) > 15:
        return False

    # 碎片化特征词
    followup_patterns = [
        "呢", "吗", "那", "这", "它",
        "还有", "有没有", "多少", "怎么样",
        "便宜", "贵", "好", "远", "近",
        "几点", "多久", "什么", "哪",
        "第", "再", "也", "换", "改",
    ]

    # 如果包含这些词，很可能是追问
    for pattern in followup_patterns:
        if pattern in text:
            return True

    # 完整实体特征（如果包含这些，通常是完整问题）
    complete_markers = [
        "航班", "机票", "飞机", "酒店", "宾馆", "路线", "怎么走", "地铁",
        "明天", "后天", "下周", "今天",
        "北京", "上海", "广州", "深圳", "杭州", "成都", "重庆",
    ]

    # 如果同时包含时间和地点，是完整问题
    has_time = any(w in text for w in ["明天", "后天", "下周", "今天", "几点"])
    has_place = any(w in text for w in ["北京", "上海", "广州", "深圳", "杭州", "成都", "重庆", "西安", "南京", "武汉"])

    if has_time and has_place:
        return False

    return False  # 默认不是追问


def rewrite_query_with_context(user_input: str, messages: List[AnyMessage]) -> str:
    """拼接上下文和当前输入，供 Guardrail 或分类器使用。

    **智能判断**：只有检测到碎片化追问时才拼接上下文，
    完整的独立问题直接返回原始输入。

    Args:
        user_input: 用户当前输入
        messages: LangGraph state 里的消息历史

    Returns:
        拼接后的完整输入，格式：
        "上一轮：用户问\"xxx\"
        当前：zzz"

        如果不是追问或没有历史，直接返回原始输入。
    """
    from customer_support_chat.app.core.logger import logger

    # 判断是否是追问
    if not is_followup_query(user_input):
        logger.debug(f"[上下文提取] 检测为完整问题，不拼接上下文: {user_input}")
        return user_input

    logger.debug(f"[上下文提取] 检测为追问，尝试拼接上下文: {user_input}")
    logger.debug(f"[上下文提取] 消息总数: {len(messages)}")

    # 调试：打印用户消息
    user_msgs = [msg for msg in messages if isinstance(msg, HumanMessage)]
    logger.debug(f"[上下文提取] 用户消息数: {len(user_msgs)}")
    if user_msgs:
        logger.debug(f"[上下文提取] 最后一条用户消息: {user_msgs[-1].content if user_msgs else 'None'}")

    context = extract_recent_context(messages, turns=1)
    if context:
        result = f"{context}\n当前：{user_input}"
        logger.debug(f"[上下文提取] 拼接后: {result[:100]}...")
        return result
    else:
        logger.debug(f"[上下文提取] 无上下文，返回原始输入: {user_input}")
        return user_input
