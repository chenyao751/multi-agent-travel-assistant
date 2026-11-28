"""本地微调模型分类器（HTTP 客户端）

通过 HTTP 调用独立的分类器服务，避免在主项目环境中加载模型。
"""

import json
import requests
from typing import Tuple
from customer_support_chat.app.core.logger import logger

# 分类器服务地址
CLASSIFIER_SERVICE_URL = "http://127.0.0.1:8001"


def classify_intent(user_input: str) -> Tuple[bool, str]:
    """使用本地微调模型进行分类（通过 HTTP 调用）

    Args:
        user_input: 用户输入（可能已经过上下文拼接）

    Returns:
        (is_safe, intent):
            - is_safe: True 表示安全，False 表示不安全
            - intent: "flight_query" | "hotel_search" | "map_navigation" | "other" | "out_of_scope" | "unknown"
    """
    try:
        # 调用分类器服务
        response = requests.post(
            f"{CLASSIFIER_SERVICE_URL}/classify",
            json={"text": user_input},
            timeout=10
        )

        if response.status_code == 200:
            result = response.json()
            is_safe = result["safe"]
            intent = result["intent"]

            logger.debug(f"分类结果: safe={is_safe}, intent={intent}")
            return is_safe, intent
        else:
            logger.error(f"分类器服务返回错误: {response.status_code} {response.text}")
            # 降级：返回安全 + other
            return True, "other"

    except requests.exceptions.ConnectionError:
        logger.error(f"无法连接到分类器服务 {CLASSIFIER_SERVICE_URL}，请确保服务已启动")
        # 降级：返回安全 + other，让大模型处理
        return True, "other"
    except requests.exceptions.Timeout:
        logger.error("分类器服务请求超时")
        return True, "other"
    except Exception as e:
        logger.error(f"本地分类器调用失败: {e}")
        return True, "other"


def check_with_local_model(user_input: str) -> Tuple[bool, str, str]:
    """使用本地模型替代 Guardrail

    这是 check_guardrails 的本地模型版本。

    Returns:
        (passed, rejection_message, intent):
            - passed: True 表示通过检查
            - rejection_message: 如果不通过，返回拒绝理由
            - intent: 用户意图分类
    """
    is_safe, intent = classify_intent(user_input)

    if not is_safe:
        logger.warning(f"本地模型拦截不安全输入: {user_input[:50]}...")
        return False, "抱歉，我无法处理这个请求。", intent

    if intent == "out_of_scope":
        logger.info(f"本地模型判定超出范围: intent={intent}")
        return False, "抱歉，这个问题超出了我的服务范围。我可以帮您查询航班、酒店、路线和公司政策。", intent

    # safe=true 且 intent 在范围内，放行
    logger.info(f"本地模型放行: intent={intent}")
    return True, "", intent


def check_service_health() -> bool:
    """检查分类器服务是否可用"""
    try:
        response = requests.get(f"{CLASSIFIER_SERVICE_URL}/health", timeout=5)
        return response.status_code == 200
    except:
        return False
