import asyncio
from typing import Any, Dict

from langchain_core.messages import AIMessage

from customer_support_chat.app.core.logger import logger
from customer_support_chat.app.graph import multi_agentic_graph
from customer_support_chat.app.services.guardrails.check import check_guardrails
from customer_support_chat.app.services.guardrails.context import rewrite_query_with_context

try:
    from web_app.app.core.user_data_manager import add_operation_log
    WEB_APP_AVAILABLE = True
except ImportError as e:
    logger.warning(f"Web app modules not available, operation log disabled: {e}")
    WEB_APP_AVAILABLE = False


def _log(session_data: Dict[str, Any], entry: Dict[str, Any]) -> None:
    if WEB_APP_AVAILABLE:
        add_operation_log(session_data["session_id"], entry)


async def process_user_message(session_data: Dict[str, Any], user_message: str) -> str:
    langgraph_config = {"configurable": session_data.get("config", {})}

    try:
        _log(session_data, {"type": "user_input", "title": "User Message", "content": user_message})

        # Get conversation history for context
        snapshot = await asyncio.to_thread(multi_agentic_graph.get_state, langgraph_config)
        messages = snapshot.values.get("messages", []) if snapshot.values else []

        # Rewrite query with context for追问 handling
        rewritten_input = rewrite_query_with_context(user_message, messages)

        # Check guardrails with context-aware input
        passed, rejection, intent = await asyncio.to_thread(check_guardrails, rewritten_input)
        if not passed:
            _log(session_data, {"type": "system_message", "title": "Guardrail", "content": rejection})
            return rejection

        result = await asyncio.to_thread(
            multi_agentic_graph.invoke, {"messages": [("user", user_message)], "intent": intent}, langgraph_config
        )

        latest_ai_response = None
        for message in result.get("messages", []):
            if isinstance(message, AIMessage) and message.tool_calls:
                for tool_call in message.tool_calls:
                    _log(session_data, {
                        "type": "tool_call",
                        "title": f"{tool_call['name']} call",
                        "content": "\n".join(f"{k}: {v}" for k, v in tool_call["args"].items()),
                    })
        for message in reversed(result.get("messages", [])):
            if isinstance(message, AIMessage) and isinstance(message.content, str) and message.content.strip():
                latest_ai_response = message.content
                break

        if latest_ai_response:
            _log(session_data, {"type": "ai_response", "title": "AI Response", "content": latest_ai_response})
            return latest_ai_response
        return "抱歉，我没有理解您的问题，可以换个说法吗？"

    except Exception as e:
        logger.error(f"An error occurred while processing the user message: {e}")
        _log(session_data, {"type": "error", "title": "Processing Error", "content": str(e)})
        return "处理请求时出现错误，请稍后重试。"
