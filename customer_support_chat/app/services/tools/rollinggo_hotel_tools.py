"""RollingGo Hotel MCP Tools

LangChain tool wrappers for RollingGo Hotel MCP service.
"""

import json
from typing import Optional, List
from langchain_core.tools import tool
from customer_support_chat.app.core.logger import logger
from customer_support_chat.app.services.integrations.rollinggo_mcp_client import get_rollinggo_client
import re


def _strip_html_tags(text: str) -> str:
    """移除 HTML 标签，只保留纯文本

    Args:
        text: 包含 HTML 标签的文本

    Returns:
        纯文本
    """
    if not text:
        return ""
    # 移除所有 HTML 标签
    clean_text = re.sub(r'<[^>]+>', '', text)
    # 移除多余空格和换行
    clean_text = re.sub(r'\s+', ' ', clean_text).strip()
    return clean_text


def _extract_hotel_essentials(hotel_data: dict) -> dict:
    """提取酒店数据的核心字段，移除冗余信息以减少 token 消耗

    Args:
        hotel_data: RollingGo API 返回的完整酒店数据

    Returns:
        只包含核心字段的精简数据
    """
    if not isinstance(hotel_data, dict):
        return hotel_data

    # 如果是酒店列表（search_hotels 返回）
    if "hotelInformationList" in hotel_data and isinstance(hotel_data["hotelInformationList"], list):
        essential_hotels = []
        for hotel in hotel_data["hotelInformationList"][:10]:  # 最多返回10个结果
            # 清洗 description：移除 HTML 标签，只保留前 30 个字符
            description = hotel.get("description", "")
            if description:
                description = _strip_html_tags(description)
                description = description[:30] if len(description) > 30 else description

            essential_hotel = {
                "hotelId": hotel.get("hotelId"),
                "name": hotel.get("name"),
                "address": hotel.get("address"),
                "starRating": hotel.get("starRating"),
                "distanceInMeters": hotel.get("distanceInMeters"),
                "bookingUrl": hotel.get("bookingUrl"),
            }

            # 价格信息
            if "price" in hotel and isinstance(hotel["price"], dict):
                price_info = hotel["price"]
                essential_hotel["price"] = {
                    "lowestPrice": price_info.get("lowestPrice"),
                    "currency": price_info.get("currency"),
                }

            # 简介：只保留前 30 个字符，移除 HTML
            if description:
                essential_hotel["description"] = description

            # 设施：只保留前 5 个
            if "hotelAmenities" in hotel and hotel["hotelAmenities"]:
                essential_hotel["hotelAmenities"] = hotel["hotelAmenities"][:5]

            # 移除空值和不需要的字段（imageUrl、tags、brand 等）
            essential_hotel = {k: v for k, v in essential_hotel.items() if v is not None}
            essential_hotels.append(essential_hotel)

        return {
            "success": hotel_data.get("success"),
            "code": hotel_data.get("code"),
            "message": hotel_data.get("message"),
            "hotelInformationList": essential_hotels
        }

    # 如果是旧格式的酒店列表（兼容）
    if "hotels" in hotel_data and isinstance(hotel_data["hotels"], list):
        essential_hotels = []
        for hotel in hotel_data["hotels"][:10]:  # 最多返回10个结果
            essential_hotel = {
                "name": hotel.get("name"),
                "address": hotel.get("address"),
                "star": hotel.get("star"),
                "price": hotel.get("price"),
                "score": hotel.get("score"),
                "url": hotel.get("url"),
                "distance": hotel.get("distance"),
            }
            # 移除空值
            essential_hotel = {k: v for k, v in essential_hotel.items() if v is not None}
            essential_hotels.append(essential_hotel)

        return {
            "count": len(essential_hotels),
            "hotels": essential_hotels
        }

    # 如果是酒店详情（get_hotel_detail 返回）
    if "hotel" in hotel_data:
        hotel = hotel_data["hotel"]
        essential_hotel = {
            "name": hotel.get("name"),
            "address": hotel.get("address"),
            "star": hotel.get("star"),
            "score": hotel.get("score"),
            "url": hotel.get("url"),
        }

        # 房型信息：只保留前 3 个房型，只保留核心字段
        if "rooms" in hotel and isinstance(hotel["rooms"], list):
            essential_rooms = []
            for room in hotel["rooms"][:3]:  # 最多 3 个房型
                essential_room = {
                    "roomName": room.get("roomName"),
                    "price": room.get("price"),
                    "breakfast": room.get("breakfast"),
                    "bedType": room.get("bedType"),
                }
                # 移除空值和冗余字段（不要 ratePlanId, cancelPolicy, roomInfo）
                essential_room = {k: v for k, v in essential_room.items() if v is not None}
                essential_rooms.append(essential_room)

            if essential_rooms:
                essential_hotel["rooms"] = essential_rooms

        return {"hotel": {k: v for k, v in essential_hotel.items() if v is not None}}

    # 如果是酒店静态信息（get_hotel_static_info 返回）
    if "staticInfo" in hotel_data:
        static_info = hotel_data["staticInfo"]

        # 清洗简介：移除 HTML 标签，限制长度
        description = static_info.get("description", "")
        if description:
            description = _strip_html_tags(description)
            # 限制描述长度为 200 字符
            if len(description) > 200:
                description = description[:200] + "..."

        essential_static = {
            "hotelName": static_info.get("hotelName"),
            "address": static_info.get("address"),
            "star": static_info.get("star"),
            "description": description if description else None,
            # 设施：最多保留 10 个
            "facilities": static_info.get("facilities", [])[:10] if static_info.get("facilities") else [],
        }

        # 移除空值
        essential_static = {k: v for k, v in essential_static.items() if v is not None}

        return {"staticInfo": essential_static}

    return hotel_data


@tool
def search_hotels(
    place: str,
    check_in_date: str,
    stay_nights: int = 1,
    adult_count: int = 2,
    star_ratings: Optional[List[float]] = None,
    max_price_per_night: Optional[float] = None,
    size: int = 5,
    place_type: str = "城市"
) -> str:
    """Search for hotels based on location, dates, and preferences.

    Args:
        place: Place name (city, landmark, or business district in Chinese, e.g., '杭州', '西湖')
        check_in_date: Check-in date in YYYY-MM-DD format
        stay_nights: Number of nights to stay (default 1)
        adult_count: Number of adults (default 2)
        star_ratings: List of star ratings to filter (e.g., [4.0, 5.0] for 4-5 star hotels)
        max_price_per_night: Maximum price per night in CNY
        size: Number of results to return (default 5)
        place_type: Type of place - '城市' (city), '商圈' (business district), '景点' (landmark)

    Returns:
        JSON string containing hotel search results with booking URLs
    """
    try:
        logger.info(f"🏨 Searching hotels in {place} for {check_in_date}, {stay_nights} nights")

        client = get_rollinggo_client()

        # Build filter options
        filter_options = {}
        if star_ratings:
            filter_options["starRatings"] = star_ratings

        # Build hotel tags
        hotel_tags = {}
        if max_price_per_night:
            hotel_tags["maxPricePerNight"] = max_price_per_night

        arguments = {
            "originQuery": f"{place}附近的酒店，{check_in_date}入住{stay_nights}晚",
            "place": place,
            "placeType": place_type,
            "checkInParam": {
                "checkInDate": check_in_date,
                "stayNights": stay_nights,
                "adultCount": adult_count
            },
            "size": size
        }

        if filter_options:
            arguments["filterOptions"] = filter_options

        if hotel_tags:
            arguments["hotelTags"] = hotel_tags

        result = client.call_tool("searchHotels", arguments)

        # 解析 JSON 字符串（MCP client 返回的是字符串）
        if isinstance(result, str):
            result = json.loads(result)

        # 裁剪数据，只保留核心字段
        essential_result = _extract_hotel_essentials(result)

        logger.info(f"🏨 Found hotels in {place}")

        return json.dumps(essential_result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to search hotels: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg,
            "place": place,
            "check_in_date": check_in_date
        }, ensure_ascii=False)


@tool
def get_hotel_detail(
    hotel_id: int,
    check_in_date: str,
    stay_nights: int = 1,
    adult_count: int = 2
) -> str:
    """Get detailed information about a specific hotel including room types and pricing.

    Args:
        hotel_id: Hotel ID from search results
        check_in_date: Check-in date in YYYY-MM-DD format
        stay_nights: Number of nights to stay (default 1)
        adult_count: Number of adults (default 2)

    Returns:
        JSON string containing detailed hotel information, room types, and booking URLs
    """
    try:
        logger.info(f"🏨 Getting details for hotel {hotel_id}")

        client = get_rollinggo_client()

        arguments = {
            "hotelId": hotel_id,
            "checkInParam": {
                "checkInDate": check_in_date,
                "stayNights": stay_nights,
                "adultCount": adult_count
            }
        }

        result = client.call_tool("getHotelDetail", arguments)

        # 裁剪数据，只保留核心字段
        essential_result = _extract_hotel_essentials(result)

        logger.info(f"🏨 Got details for hotel {hotel_id}")

        return json.dumps(essential_result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to get hotel detail: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg,
            "hotel_id": hotel_id
        }, ensure_ascii=False)


@tool
def get_hotel_static_info(
    hotel_id: int,
    info_types: Optional[List[str]] = None
) -> str:
    """Get static information about a hotel (facilities, policies, location, photos).

    Args:
        hotel_id: Hotel ID
        info_types: List of info types to retrieve. Options:
            - 'basic': Basic information
            - 'location': Location details
            - 'policies': Hotel policies
            - 'facilities': Facilities and amenities
            - 'photos': Hotel photos
            - 'tags': Feature tags
            If None, returns all information.

    Returns:
        JSON string containing hotel static information
    """
    try:
        logger.info(f"🏨 Getting static info for hotel {hotel_id}")

        client = get_rollinggo_client()

        arguments = {
            "hotelId": hotel_id
        }

        if info_types:
            arguments["infoTypes"] = info_types

        result = client.call_tool("getHotelStaticInfo", arguments)

        # 裁剪数据，移除 HTML 标签和冗余信息
        essential_result = _extract_hotel_essentials(result)

        logger.info(f"🏨 Got static info for hotel {hotel_id}")

        return json.dumps(essential_result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to get hotel static info: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg,
            "hotel_id": hotel_id
        }, ensure_ascii=False)


@tool
def get_hotel_search_tags() -> str:
    """Get all available hotel feature tags supported by the platform.

    Use this to understand what tags users can filter by, such as:
    - Free WiFi
    - Swimming pool
    - Family-friendly
    - Near subway
    - Breakfast included
    etc.

    Returns:
        JSON string containing list of all supported hotel tags
    """
    try:
        logger.info(f"🏨 Getting hotel search tags")

        client = get_rollinggo_client()

        result = client.call_tool("getHotelSearchTags", {})

        logger.info(f"🏨 Got hotel search tags")

        return json.dumps(result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to get hotel search tags: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg
        }, ensure_ascii=False)
