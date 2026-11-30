"""AMap (高德地图) MCP Tools

LangChain tool wrappers for AMap MCP service.
Focus on route planning and navigation services.
"""

import json
from typing import Optional
from langchain_core.tools import tool
from customer_support_chat.app.core.logger import logger
from customer_support_chat.app.services.integrations.amap_mcp_client import get_amap_client


def _extract_place_essentials(places_data: dict) -> dict:
    """提取 POI 数据的核心字段，移除冗余信息以减少 token 消耗

    Args:
        places_data: 高德 API 返回的完整数据

    Returns:
        只包含核心字段的精简数据
    """
    if not isinstance(places_data, dict):
        return places_data

    # 如果有 pois 列表，裁剪每个 POI
    if "pois" in places_data and isinstance(places_data["pois"], list):
        essential_pois = []
        for poi in places_data["pois"][:5]:  # 最多返回5个结果
            essential_poi = {
                "name": poi.get("name"),
                "address": poi.get("address"),
                "location": poi.get("location"),
                "type": poi.get("type"),
                "tel": poi.get("tel"),
                "adname": poi.get("adname"),  # 区名
                "cityname": poi.get("cityname"),
            }
            # 移除空值
            essential_poi = {k: v for k, v in essential_poi.items() if v}
            essential_pois.append(essential_poi)

        return {
            "count": places_data.get("count"),
            "pois": essential_pois
        }

    return places_data


def _extract_route_essentials(route_data: dict) -> dict:
    """提取路线规划数据的核心字段

    Args:
        route_data: 高德 API 返回的完整路线数据

    Returns:
        只包含核心字段的精简数据
    """
    if not isinstance(route_data, dict):
        return route_data

    # 步行/骑行路线
    if "route" in route_data and "paths" in route_data["route"]:
        paths = route_data["route"]["paths"]
        if paths and len(paths) > 0:
            path = paths[0]
            essential_steps = []

            if "steps" in path:
                for step in path["steps"][:10]:  # 最多10步
                    essential_steps.append({
                        "instruction": step.get("instruction"),
                        "distance": step.get("distance"),
                        "duration": step.get("duration"),
                        "road": step.get("road"),
                    })

            return {
                "distance": path.get("distance"),
                "duration": path.get("duration"),
                "steps": essential_steps
            }

    # 公交路线
    if "route" in route_data and "transits" in route_data["route"]:
        transits = route_data["route"]["transits"]
        essential_transits = []

        for transit in transits[:3]:  # 最多3个方案
            essential_transits.append({
                "distance": transit.get("distance"),
                "duration": transit.get("duration"),
                "walking_distance": transit.get("walking_distance"),
                "cost": transit.get("cost"),
            })

        return {
            "transits": essential_transits,
            "count": route_data["route"].get("count")
        }

    return route_data


@tool
def geocode_address(address: str, city: Optional[str] = None) -> str:
    """Convert a detailed address to GPS coordinates (latitude and longitude).

    Args:
        address: Detailed address (e.g., '北京市朝阳区阜通东大街6号')
        city: City name (optional, helps with accuracy)

    Returns:
        JSON string containing location coordinates
    """
    try:
        logger.info(f"🗺️ Geocoding address: {address}")

        client = get_amap_client()
        result = client.geocode(address, city)

        logger.info(f"🗺️ Geocoded: {address}")

        return json.dumps(result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to geocode address: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg,
            "address": address
        }, ensure_ascii=False)


@tool
def reverse_geocode(location: str) -> str:
    """Convert GPS coordinates to detailed address information.

    Args:
        location: GPS coordinates in format 'longitude,latitude' (e.g., '116.481488,39.990464')

    Returns:
        JSON string containing address components (province, city, district, etc.)
    """
    try:
        logger.info(f"🗺️ Reverse geocoding: {location}")

        client = get_amap_client()
        result = client.reverse_geocode(location)

        logger.info(f"🗺️ Reverse geocoded: {location}")

        return json.dumps(result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to reverse geocode: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg,
            "location": location
        }, ensure_ascii=False)


@tool
def plan_walking_route(origin: str, destination: str) -> str:
    """Plan a walking route between two locations (up to 100km).

    Args:
        origin: Origin coordinates 'longitude,latitude' (e.g., '116.481028,39.989643')
        destination: Destination coordinates 'longitude,latitude'

    Returns:
        JSON string containing route details (distance, duration, steps)
    """
    try:
        logger.info(f"🚶 Planning walking route: {origin} → {destination}")

        client = get_amap_client()
        result = client.plan_walking(origin, destination)

        # 裁剪数据，只保留核心字段
        essential_result = _extract_route_essentials(result)

        logger.info(f"🚶 Walking route planned")

        return json.dumps(essential_result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to plan walking route: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg,
            "origin": origin,
            "destination": destination
        }, ensure_ascii=False)


@tool
def plan_bicycling_route(origin: str, destination: str) -> str:
    """Plan a bicycling route between two locations (up to 500km).

    Considers factors like overpasses, one-way streets, and road closures.

    Args:
        origin: Origin coordinates 'longitude,latitude' (e.g., '116.481028,39.989643')
        destination: Destination coordinates 'longitude,latitude'

    Returns:
        JSON string containing route details (distance, duration, steps)
    """
    try:
        logger.info(f"🚴 Planning bicycling route: {origin} → {destination}")

        client = get_amap_client()
        result = client.plan_bicycling(origin, destination)

        # 裁剪数据，只保留核心字段
        essential_result = _extract_route_essentials(result)

        logger.info(f"🚴 Bicycling route planned")

        return json.dumps(essential_result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to plan bicycling route: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg,
            "origin": origin,
            "destination": destination
        }, ensure_ascii=False)


@tool
def plan_driving_route(origin: str, destination: str) -> str:
    """Plan a driving route for cars between two locations.

    Args:
        origin: Origin coordinates 'longitude,latitude' (e.g., '116.481028,39.989643')
        destination: Destination coordinates 'longitude,latitude'

    Returns:
        JSON string containing route details (distance, duration, path information)
    """
    try:
        logger.info(f"🚗 Planning driving route: {origin} → {destination}")

        client = get_amap_client()
        result = client.plan_driving(origin, destination)

        # 裁剪数据，只保留核心字段
        essential_result = _extract_route_essentials(result)

        logger.info(f"🚗 Driving route planned")

        return json.dumps(essential_result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to plan driving route: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg,
            "origin": origin,
            "destination": destination
        }, ensure_ascii=False)


@tool
def plan_transit_route(
    origin: str,
    destination: str,
    city: str,
    cityd: Optional[str] = None
) -> str:
    """Plan a public transit route (bus, subway, train) between two locations.

    For cross-city travel, both origin city and destination city must be provided.

    Args:
        origin: Origin coordinates 'longitude,latitude' (e.g., '116.481028,39.989643')
        destination: Destination coordinates 'longitude,latitude'
        city: Origin city name (e.g., '北京')
        cityd: Destination city name (required for cross-city travel)

    Returns:
        JSON string containing transit route details
    """
    try:
        logger.info(f"🚇 Planning transit route: {origin} → {destination}")

        client = get_amap_client()
        result = client.plan_transit(origin, destination, city, cityd)

        # 裁剪数据，只保留核心字段
        essential_result = _extract_route_essentials(result)

        logger.info(f"🚇 Transit route planned")

        return json.dumps(essential_result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to plan transit route: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg,
            "origin": origin,
            "destination": destination
        }, ensure_ascii=False)


@tool
def measure_distance(origin: str, destination: str) -> str:
    """Measure the distance between two GPS coordinates.

    Args:
        origin: Origin coordinates 'longitude,latitude' (e.g., '116.481028,39.989643')
        destination: Destination coordinates 'longitude,latitude'

    Returns:
        JSON string containing distance and estimated duration
    """
    try:
        logger.info(f"📏 Measuring distance: {origin} → {destination}")

        client = get_amap_client()
        result = client.measure_distance(origin, destination)

        logger.info(f"📏 Distance measured")

        return json.dumps(result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to measure distance: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg,
            "origin": origin,
            "destination": destination
        }, ensure_ascii=False)


@tool
def search_place_by_keyword(keywords: str, city: Optional[str] = None) -> str:
    """Search for POI (Point of Interest) locations by keyword.

    Args:
        keywords: Search keywords (e.g., '星巴克', '北京大学', '酒店')
        city: City name to limit search (optional, e.g., '北京')

    Returns:
        JSON string containing list of matching places with details
    """
    try:
        logger.info(f"🔍 Searching places: {keywords}")

        client = get_amap_client()
        result = client.search_place(keywords, city)

        # 裁剪数据，只保留核心字段
        essential_result = _extract_place_essentials(result)

        logger.info(f"🔍 Found places for: {keywords}")

        return json.dumps(essential_result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to search places: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg,
            "keywords": keywords
        }, ensure_ascii=False)


@tool
def search_nearby_places(
    keywords: str,
    location: str,
    radius: Optional[int] = None
) -> str:
    """Search for nearby POI locations around a specific coordinate.

    Args:
        keywords: Search keywords (e.g., '餐厅', '地铁站', '银行')
        location: Center point coordinates 'longitude,latitude' (e.g., '116.481028,39.989643')
        radius: Search radius in meters (optional, default 1000m)

    Returns:
        JSON string containing list of nearby places
    """
    try:
        logger.info(f"🔍 Searching nearby: {keywords} near {location}")

        client = get_amap_client()
        result = client.search_around(keywords, location, radius)

        # 裁剪数据，只保留核心字段
        essential_result = _extract_place_essentials(result)

        logger.info(f"🔍 Found nearby places")

        return json.dumps(essential_result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to search nearby places: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg,
            "keywords": keywords,
            "location": location
        }, ensure_ascii=False)


@tool
def get_place_detail(poi_id: str) -> str:
    """Get detailed information about a specific POI location.

    Args:
        poi_id: POI ID obtained from search results

    Returns:
        JSON string containing detailed place information
    """
    try:
        logger.info(f"🔍 Getting place detail: {poi_id}")

        client = get_amap_client()
        result = client.get_place_detail(poi_id)

        # 裁剪数据，只保留核心字段
        if isinstance(result, dict) and "pois" in result:
            essential_result = _extract_place_essentials(result)
        else:
            essential_result = result

        logger.info(f"🔍 Got place detail")

        return json.dumps(essential_result, ensure_ascii=False, indent=2)

    except Exception as e:
        error_msg = f"Failed to get place detail: {str(e)}"
        logger.error(f"❌ {error_msg}")

        return json.dumps({
            "error": error_msg,
            "poi_id": poi_id
        }, ensure_ascii=False)
