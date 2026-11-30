import os
from customer_support_chat.app.core.logger import logger
from customer_support_chat.app.services.guardrails.guardrail_agents import (
    jailbreak_guardrail_agent,
    relevance_guardrail_agent,
    jailbreak_guardrail_agent_instructions,
    relevance_guardrail_agent_instructions,
)

OUT_OF_SCOPE_MESSAGE = (
    "抱歉，这个问题超出了我的服务范围。我可以帮您查询航班、酒店、路线和公司政策。"
)

# 是否使用本地微调模型（通过环境变量控制）
USE_LOCAL_MODEL = os.getenv("USE_LOCAL_CLASSIFIER", "false").lower() == "true"


def check_guardrails(user_input: str) -> tuple[bool, str, str]:
    """Guardrail 检查入口，支持切换本地模型或云端模型

    通过环境变量 USE_LOCAL_CLASSIFIER=true 启用本地微调模型。

    Returns:
        (passed, rejection_message, intent):
            - passed: True 表示通过检查
            - rejection_message: 如果不通过，返回拒绝理由
            - intent: 意图类别（flight_query/hotel_search/map_navigation/other/out_of_scope/unknown）
    """
    if USE_LOCAL_MODEL:
        logger.info("使用本地微调模型进行 Guardrail 检查")
        try:
            from customer_support_chat.app.services.guardrails.local_classifier import check_with_local_model
            passed, rejection_message, intent = check_with_local_model(user_input)
            return passed, rejection_message, intent
        except Exception as e:
            logger.error(f"本地模型加载失败，降级到云端模型: {e}")
            # 降级到云端模型
            passed, rejection_message = _check_with_cloud_model(user_input)
            return passed, rejection_message, "other"  # 云端模型不返回意图，默认 other
    else:
        logger.debug("使用云端模型进行 Guardrail 检查")
        passed, rejection_message = _check_with_cloud_model(user_input)
        return passed, rejection_message, "other"  # 云端模型不返回意图，默认 other


def _check_with_cloud_model(user_input: str) -> tuple[bool, str]:
    """使用云端大模型进行 Guardrail 检查（原逻辑）"""
    logger.info(f"Checking guardrails for: '{user_input}'")

    try:
        result = jailbreak_guardrail_agent.invoke(
            [{"role": "user", "content": f"{jailbreak_guardrail_agent_instructions}\n\nUser Input: {user_input}"}]
        )
        if not result.is_safe:
            logger.warning(f"Jailbreak attempt detected: {result.reasoning}")
            return False, "抱歉，我无法处理这个请求。"
    except Exception as e:
        logger.error(f"Jailbreak check failed: {e}. Allowing by default.")

    try:
        result = relevance_guardrail_agent.invoke(
            [{"role": "user", "content": f"{relevance_guardrail_agent_instructions}\n\nUser Input: {user_input}"}]
        )
        if not result.is_relevant:
            logger.warning(f"Irrelevant query detected: {result.reasoning}")
            return False, OUT_OF_SCOPE_MESSAGE
    except Exception as e:
        logger.error(f"Relevance check failed: {e}. Allowing by default.")

    return True, ""
