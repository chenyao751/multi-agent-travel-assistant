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


def check_guardrails(user_input: str) -> tuple[bool, str]:
    """Return (passed, rejection_message). Only looks at the raw user text, never graph state."""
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
