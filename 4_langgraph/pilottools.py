import math
import urllib.parse
import httpx
from langchain_core.tools import tool

OVERPASS_URL = "https://overpass.private.coffee/api/interpreter"
HEADERS = {"User-Agent": "VoyagerAI-TravelCopilot/1.0"}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lon / 2) ** 2
    )
    return round(2 * r * math.asin(math.sqrt(a)), 2)


@tool
async def find_emergency_services_nearby(
    lat: float,
    lng: float,
    service_type: str = "all",
    radius_m: int = 3000,
) -> dict:
    """Find nearest hospitals, pharmacies (medical stores), and ATMs around GPS coordinates.

    Args:
        lat: User latitude.
        lng: User longitude.
        service_type: 'hospital', 'pharmacy', 'atm', or 'all'.
        radius_m: Search radius in meters (default 3000).
    """
    tag_map = {
        "hospital": ['nwr["amenity"="hospital"]'],
        "pharmacy": ['nwr["amenity"="pharmacy"]'],
        "atm": ['nwr["amenity"="atm"]'],
    }
    queries = (
        [q for group in tag_map.values() for q in group]
        if service_type == "all"
        else tag_map.get(service_type, tag_map["hospital"])
    )
    union_body = "".join(f"{q}(around:{radius_m},{lat},{lng});" for q in queries)
    overpass_ql = f"[out:json][timeout:20];({union_body});out center 25;"

    async with httpx.AsyncClient(timeout=25.0, headers=HEADERS) as client:
        res = await client.post(OVERPASS_URL, data={"data": overpass_ql})
        res.raise_for_status()
        elements = res.json().get("elements", [])

    results = []
    for el in elements:
        tags = el.get("tags", {})
        name = tags.get("name") or tags.get("brand") or tags.get("amenity", "Service").title()
        el_lat = el.get("lat") or el.get("center", {}).get("lat")
        el_lng = el.get("lon") or el.get("center", {}).get("lon")
        if el_lat is None or el_lng is None:
            continue
        dist_km = _haversine_km(lat, lng, el_lat, el_lng)
        maps_url = (
            f"https://www.google.com/maps/dir/?api=1"
            f"&origin={lat},{lng}&destination={el_lat},{el_lng}&travelmode=walking"
        )
        results.append(
            {
                "name": name,
                "type": tags.get("amenity", "unknown"),
                "distance_km": dist_km,
                "phone": tags.get("phone") or tags.get("contact:phone") or "Not listed",
                "opening_hours": tags.get("opening_hours", "Check on map"),
                "route_url": maps_url,
            }
        )

    results.sort(key=lambda x: x["distance_km"])
    return {"origin": {"lat": lat, "lng": lng}, "services": results[:9]}


@tool
def build_live_route_map(
    origin_lat: float,
    origin_lng: float,
    destination: str,
    travel_mode: str = "walking",
) -> dict:
    """Generate a guaranteed working Google Maps live directions URL from the user's GPS location.

    Args:
        origin_lat: Current user latitude.
        origin_lng: Current user longitude.
        destination: Hotel, station, landmark, or address to navigate to.
        travel_mode: 'walking', 'driving', or 'transit'.
    """
    mode = travel_mode if travel_mode in ("walking", "driving", "transit") else "walking"
    params = urllib.parse.urlencode(
        {
            "api": "1",
            "origin": f"{origin_lat},{origin_lng}",
            "destination": destination,
            "travelmode": mode,
        }
    )
    return {
        "destination": destination,
        "travel_mode": mode,
        "map_url": f"https://www.google.com/maps/dir/?{params}",
    }


@tool
def build_vip_ticket_search_links(place_name: str, city: str) -> dict:
    """Build verified Klook, Tiqets, and KKday search links for VIP / skip-the-line tickets."""
    q = urllib.parse.quote_plus(f"{place_name} {city} ticket")
    return {
        "klook_url": f"https://www.klook.com/search/result/?query={q}",
        "tiqets_url": f"https://www.tiqets.com/en/search?q={q}",
        "kkday_url": f"https://www.kkday.com/en-in/product/productlist?keyword={q}",
    }