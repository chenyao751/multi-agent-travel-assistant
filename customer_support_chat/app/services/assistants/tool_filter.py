"""意图到工具的映射配置

根据微调模型的意图分类结果，动态选择对应的工具子集。
"""

from customer_support_chat.app.services.tools import lookup_policy
from customer_support_chat.app.services.tools.aviation_mcp_tools import (
    get_today_date,
    search_flights_realtime,
    search_flight_by_number,
    get_flight_transfer_info,
    get_flight_happiness_index,
    get_airport_weather,
    search_flight_itineraries,
    get_flight_prices,
    get_realtime_aircraft_location,
)
from customer_support_chat.app.services.tools.rollinggo_hotel_tools import (
    search_hotels,
    get_hotel_detail,
    get_hotel_static_info,
    get_hotel_search_tags,
)
from customer_support_chat.app.services.tools.amap_route_tools import (
    geocode_address,
    reverse_geocode,
    plan_walking_route,
    plan_bicycling_route,
    plan_driving_route,
    plan_transit_route,
    measure_distance,
    search_place_by_keyword,
    search_nearby_places,
    get_place_detail,
)
from langchain_community.tools.ddg_search.tool import DuckDuckGoSearchResults

# 意图到工具的映射
INTENT_TO_TOOLS = {
    "flight_query": [
        get_today_date,
        search_flights_realtime,
        search_flight_by_number,
        get_flight_transfer_info,
        get_flight_happiness_index,
        get_airport_weather,
        search_flight_itineraries,
        get_flight_prices,
        get_realtime_aircraft_location,
        lookup_policy,  # 可以查询退改签政策
    ],
    "hotel_search": [
        search_hotels,
        get_hotel_detail,
        get_hotel_static_info,
        get_hotel_search_tags,
        lookup_policy,  # 可以查询预订政策
    ],
    "map_navigation": [
        geocode_address,
        reverse_geocode,
        plan_walking_route,
        plan_bicycling_route,
        plan_driving_route,
        plan_transit_route,
        measure_distance,
        search_place_by_keyword,
        search_nearby_places,
        get_place_detail,
    ],
    "other": [
        lookup_policy,  # 闲聊、政策查询
    ],
    "out_of_scope": [
        # 超出范围的问题不提供任何工具
    ],
    "unknown": [
        # 不安全的输入不提供任何工具（实际上会被 Guardrail 拦截）
    ],
}

# 所有工具的完整列表（降级方案）
ALL_TOOLS = [
    DuckDuckGoSearchResults(max_results=10),
    get_today_date,
    # Aviation MCP tools
    search_flights_realtime,
    search_flight_by_number,
    get_flight_transfer_info,
    get_flight_happiness_index,
    get_airport_weather,
    search_flight_itineraries,
    get_flight_prices,
    get_realtime_aircraft_location,
    # RollingGo Hotel MCP tools
    search_hotels,
    get_hotel_detail,
    get_hotel_static_info,
    get_hotel_search_tags,
    # AMap (高德地图) MCP tools
    geocode_address,
    reverse_geocode,
    plan_walking_route,
    plan_bicycling_route,
    plan_driving_route,
    plan_transit_route,
    measure_distance,
    search_place_by_keyword,
    search_nearby_places,
    get_place_detail,
    # Policy
    lookup_policy,
]


def get_tools_by_intent(intent: str) -> list:
    """根据意图返回对应的工具列表

    Args:
        intent: 意图类别（flight_query/hotel_search/map_navigation/other/out_of_scope/unknown）

    Returns:
        工具列表，如果意图未知则返回所有工具
    """
    tools = INTENT_TO_TOOLS.get(intent, ALL_TOOLS)

    # 如果工具列表为空（如 out_of_scope），至少返回 lookup_policy
    if not tools and intent != "unknown":
        tools = [lookup_policy]

    return tools
