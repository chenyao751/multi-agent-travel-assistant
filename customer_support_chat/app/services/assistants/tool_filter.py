"""意图到工具的映射配置

根据用户意图动态过滤工具，减少传递给主模型的工具数量。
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
        lookup_policy,  # 可能需要查询退改签政策
    ],
    "hotel_search": [
        search_hotels,
        get_hotel_detail,
        get_hotel_static_info,
        get_hotel_search_tags,
        lookup_policy,  # 可能需要查询预订政策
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
        lookup_policy,
        DuckDuckGoSearchResults(max_results=10),
    ],
    "out_of_scope": [
        # 超出范围的问题不提供任何工具
    ],
}

# 全部工具（作为降级方案）
ALL_TOOLS = [
    DuckDuckGoSearchResults(max_results=10),
    get_today_date,
    search_flights_realtime,
    search_flight_by_number,
    get_flight_transfer_info,
    get_flight_happiness_index,
    get_airport_weather,
    search_flight_itineraries,
    get_flight_prices,
    get_realtime_aircraft_location,
    search_hotels,
    get_hotel_detail,
    get_hotel_static_info,
    get_hotel_search_tags,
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
    lookup_policy,
]


def get_tools_by_intent(intent: str) -> list:
    """根据意图获取工具列表

    Args:
        intent: 用户意图（flight_query/hotel_search/map_navigation/other/out_of_scope/unknown）

    Returns:
        工具列表
    """
    if not intent or intent == "unknown":
        # 未知意图，返回全部工具作为降级
        return ALL_TOOLS

    return INTENT_TO_TOOLS.get(intent, ALL_TOOLS)
