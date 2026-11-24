from typing import List, Dict
from qdrant_client import QdrantClient
from customer_support_chat.app.core.settings import get_settings
from customer_support_chat.app.core.logger import logger


def handle_tool_error(state) -> dict:
    error = state.get("error")
    tool_calls = state["messages"][-1].tool_calls
    return {
        "messages": [
            {
                "type": "tool",
                "content": f"Error: {repr(error)}\nPlease fix your mistakes.",
                "tool_call_id": tc["id"],
            }
            for tc in tool_calls
        ]
    }


def create_tool_node_with_fallback(tools: list):
    from langchain_core.runnables import RunnableLambda
    from langgraph.prebuilt import ToolNode

    return ToolNode(tools).with_fallbacks(
        [RunnableLambda(handle_tool_error)], exception_key="error"
    )


def get_qdrant_client():
    settings = get_settings()
    try:
        # Use API key if provided (for cloud Qdrant), otherwise connect without it (for local)
        if settings.QDRANT_KEY:
            client = QdrantClient(
                url=settings.QDRANT_URL,
                api_key=settings.QDRANT_KEY,
                timeout=60,
            )
        else:
            client = QdrantClient(url=settings.QDRANT_URL, timeout=60)
        collections = client.get_collections()
        logger.info(f"Connected to Qdrant successfully. Found {len(collections.collections)} existing collections.")
        return client
    except Exception as e:
        logger.error(f"Failed to connect to Qdrant server at {settings.QDRANT_URL}. Error: {str(e)}")
        raise
