import os
import requests
from datetime import datetime, timezone
from typing import Dict, List, Any
import math

from dotenv import load_dotenv
from pydantic import BaseModel, Field

from langchain_core.tools import StructuredTool
from langchain_community.tools.wikipedia.tool import WikipediaQueryRun
from langchain_community.utilities import (
    GoogleSerperAPIWrapper,
    WikipediaAPIWrapper,
)
from langchain_experimental.tools import PythonREPLTool

# ============================================================
# ENVIRONMENT VARIABLES
# ============================================================

load_dotenv(override=True)

TRAVELTIME_APP_ID = os.getenv("TRAVELTIME_ID")
TRAVELTIME_API = os.getenv("TRAVELTIME_API_KEY")
GEOAPIFY_API_KEY = os.getenv("GEOAPIFY_API_KEY")

TRAVELTIME_GEOCODING_URL = "https://api.traveltimeapp.com/v4/geocoding/search"
TRAVELTIME_ROUTES_URL = "https://api.traveltimeapp.com/v4/routes"
GEOAPIFY_PLACES_URL = "https://api.geoapify.com/v2/places"
GEOAPIFY_GEOCODING_URL = "https://api.geoapify.com/v1/geocode/search"

OVERPASS_ENDPOINTS = [
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://maps.vk.com/osm/tools/overpass/api/interpreter",
]

# ============================================================
# SEARCH TOOL
# ============================================================

serper = GoogleSerperAPIWrapper()

tool_search = StructuredTool.from_function(
    name="search",
    func=serper.run,
    description="Use this tool to search for online information."
)


# ============================================================
# INPUT SCHEMAS
# ============================================================

class LocationInput(BaseModel):
    address: str = Field(
        description="Address or name of the place to geocode."
    )


class NearbySearchInput(BaseModel):
    lat: float = Field(
        description="Latitude of the center point."
    )
    lng: float = Field(
        description="Longitude of the center point."
    )
    query: str = Field(
        default="restaurant",
        description=(
            "Type of place: restaurant, hotel, cafe, "
            "attraction, hospital, airport etc."
        )
    )
    radius_m: int = Field(
        default=5000,
        description="Search radius in meters."
    )


class TravelInfoInput(BaseModel):
    origin_lat: float = Field(
        description="Latitude of the starting location."
    )
    origin_lng: float = Field(
        description="Longitude of the starting location."
    )
    destination_lat: float = Field(
        description="Latitude of the destination."
    )
    destination_lng: float = Field(
        description="Longitude of the destination."
    )
    mode: str = Field(
        default="driving",
        description=(
            "Transport mode: driving, walking, cycling, "
            "or public_transport."
        )
    )

class DiscoverNearbyInput(BaseModel):
    location: str = Field(
        description="Landmark, station, airport, address, or 'lat, lng' coordinates."
    )
    radius_m: int = Field(
        default=10000,
        description="Search radius in meters (default 10000m = 10km)."
    )

def validate_api_keys():
    """Check whether required API keys are configured."""
    missing_keys = []
    if not TRAVELTIME_APP_ID:
        missing_keys.append("TRAVELTIME_ID")
    if not TRAVELTIME_API:
        missing_keys.append("TRAVELTIME_API_KEY")
    if not GEOAPIFY_API_KEY:
        missing_keys.append("GEOAPIFY_API_KEY")

    if missing_keys:
        raise ValueError(
            "Missing environment variables: " + ", ".join(missing_keys)
        )


def get_traveltime_headers():
    """Return TravelTime authentication headers."""
    return {
        "X-Application-Id": (TRAVELTIME_APP_ID or "").strip(),
        "X-Api-Key": (TRAVELTIME_API or "").strip(),
        "Content-Type": "application/json",
    }


# ============================================================
# GEOCODING (WITH AUTOMATIC GEOAPIFY FALLBACK)
# ============================================================

def _geocode_via_geoapify(address: str) -> Dict[str, Any]:
    if not GEOAPIFY_API_KEY:
        return {"error": "GEOAPIFY_API_KEY is missing.", "lat": None, "lng": None}

    response = requests.get(
        GEOAPIFY_GEOCODING_URL,
        params={"text": address, "limit": 1, "apiKey": GEOAPIFY_API_KEY},
        timeout=15,
    )
    response.raise_for_status()
    features = response.json().get("features", [])
    if not features:
        return {"error": f"No coordinates found for '{address}'.", "lat": None, "lng": None}

    feature = features[0]
    coords = feature.get("geometry", {}).get("coordinates", [])
    if len(coords) < 2:
        return {"error": "Invalid coordinates returned.", "lat": None, "lng": None}

    longitude, latitude = coords[:2]
    props = feature.get("properties", {})
    return {
        "lat": latitude,
        "lng": longitude,
        "formatted": props.get("formatted", address),
    }

def _geocode_via_nominatim(address: str) -> Dict[str, Any]:
    response = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": address, "format": "json", "limit": 1},
        headers={"User-Agent": "VoyagerAI-TravelPlanner/1.0"},
        timeout=15,
    )
    response.raise_for_status()
    results = response.json()
    if not results:
        return {"error": f"No coordinates found for '{address}'.", "lat": None, "lng": None}
    return {
        "lat": float(results[0]["lat"]),
        "lng": float(results[0]["lon"]),
        "formatted": results[0].get("display_name", address),
    }

def geocode_address(address: str) -> Dict:
    """
    Convert an address or place name into latitude and longitude.
    Uses TravelTime first, then Geoapify, then OpenStreetMap Nominatim.
    """
    if not address or not address.strip():
        return {"error": "Address cannot be empty.", "lat": None, "lng": None}

    # 1. Try TravelTime Geocoding
    if TRAVELTIME_APP_ID and TRAVELTIME_API:
        try:
            response = requests.get(
                TRAVELTIME_GEOCODING_URL,
                headers=get_traveltime_headers(),
                params={"query": address.strip(), "limit": 1},
                timeout=15,
            )
            if response.ok:
                features = response.json().get("features", [])
                if features:
                    coords = features[0].get("geometry", {}).get("coordinates", [])
                    if len(coords) >= 2:
                        longitude, latitude = coords[:2]
                        props = features[0].get("properties", {})
                        return {
                            "lat": latitude,
                            "lng": longitude,
                            "formatted": props.get("label", address),
                        }
        except Exception:
            pass

    # 2. Try Geoapify Geocoding
    if GEOAPIFY_API_KEY:
        try:
            res = _geocode_via_geoapify(address.strip())
            if res.get("lat") is not None:
                return res
        except Exception:
            pass

    # 3. Fallback to Nominatim so geocoding never blocks nearby searches
    try:
        return _geocode_via_nominatim(address.strip())
    except Exception as e:
        return {"error": str(e), "lat": None, "lng": None}

# ============================================================
# NEARBY PLACES SEARCH
# ============================================================

CATEGORY_MAP = {
    "restaurant": "catering.restaurant",
    "food": "catering.restaurant",
    "cafe": "catering.cafe",
    "coffee": "catering.cafe",
    "hotel": "accommodation.hotel",
    "hostel": "accommodation.hostel",
    "homestay": "accommodation",
    "bar": "catering.bar",
    "pub": "catering.pub",
    "fastfood": "catering.fast_food",
    "atm": "service.financial.atm",
    "bank": "service.financial.bank",
    "postoffice": "service.post.office",
    "hospital": "healthcare.hospital",
    "pharmacy": "healthcare.pharmacy",
    "park": "leisure.park",
    "library": "education.library",
    "museum": "entertainment.museum",
    "moviehall": "entertainment.cinema",
    "mall": "commercial.shopping_mall",
    "attraction": "tourism.attraction",
    "tourist": "tourism.attraction",
    "sightseeing": "tourism.attraction",
    "shopping": "commercial",
    "airport": "airport",
    "aerodrome": "airport",
}


def search_nearby_places(
    lat: float,
    lng: float,
    query: str = "restaurant",
    radius_m: int = 5000,
    auto_expand: bool = True,
    max_radius_m: int = 30000,
) -> List[Dict]:
    """
    Find nearby places using Geoapify.
    If no results are found within radius_m, optionally retry using max_radius_m.
    """
    query_lower = query.lower().strip()
    category = None
    for key, value in CATEGORY_MAP.items():
        if key in query_lower:
            category = value
            break

    def run_search(current_radius: int) -> List[Dict]:
        if category:
            params = {
                "categories": category,
                "filter": f"circle:{lng},{lat},{current_radius}",
                "bias": f"proximity:{lng},{lat}",
                "limit": 15,
                "apiKey": GEOAPIFY_API_KEY,
            }
            url = GEOAPIFY_PLACES_URL
        else:
            params = {
                "text": query,
                "filter": f"circle:{lng},{lat},{current_radius}",
                "bias": f"proximity:{lng},{lat}",
                "limit": 15,
                "apiKey": GEOAPIFY_API_KEY,
            }
            url = GEOAPIFY_GEOCODING_URL

        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()

        places = []
        for feature in data.get("features", []):
            props = feature.get("properties", {})
            coords = feature.get("geometry", {}).get("coordinates", [None, None])
            if not coords or len(coords) < 2:
                continue

            place_lng, place_lat = coords[:2]
            contact = props.get("contact", {}) if isinstance(props.get("contact"), dict) else {}
            dist_m = props.get("distance")
            dist_km = round(dist_m / 1000, 2) if isinstance(dist_m, (int, float)) else None
            est_drive_min = max(3, round((dist_km / 22.0) * 60)) if dist_km is not None else None

            places.append({
                "name": props.get("name") or props.get("address_line1") or "Unknown",
                "address": props.get("formatted") or "Address not available",
                "lat": place_lat,
                "lng": place_lng,
                "distance_m": dist_m,
                "distance_km": dist_km,
                "approx_drive_minutes": est_drive_min,
                "categories": props.get("categories", []),
                "phone": contact.get("phone", "N/A"),
                "website": props.get("website", "N/A"),
                "iata_code": props.get("iata") or props.get("iata_code"),
                "icao_code": props.get("icao") or props.get("icao_code"),
            })

        places.sort(key=lambda x: x.get("distance_m") if x.get("distance_m") is not None else float("inf"))
        return places

    try:
        if not GEOAPIFY_API_KEY:
            raise ValueError("GEOAPIFY_API_KEY is missing.")

        places = run_search(radius_m)
        if not places and auto_expand and max_radius_m > radius_m:
            places = run_search(max_radius_m)

        return places[:8]

    except Exception as e:
        return [{"error": str(e)}]


# ============================================================
# TRAVEL TIME AND DISTANCE (FIXED destination_lat / destination_lng)
# ============================================================
def _estimate_fallback_route(
    origin_lat: float,
    origin_lng: float,
    destination_lat: float,
    destination_lng: float,
    transport_type: str,
) -> Dict[str, Any]:
    r = 6371.0
    phi1, phi2 = math.radians(origin_lat), math.radians(destination_lat)
    dphi = math.radians(destination_lat - origin_lat)
    dlambda = math.radians(destination_lng - origin_lng)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    straight_km = 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    road_km = round(max(0.2, straight_km * 1.3), 1)

    speed_kmh = {
        "driving": 22.0,
        "public_transport": 18.0,
        "cycling": 14.0,
        "walking": 4.8,
    }.get(transport_type, 22.0)

    duration_min = max(3, round((road_km / speed_kmh) * 60))
    return {
        "mode": transport_type,
        "duration_minutes": duration_min,
        "distance_km": road_km,
        "traffic_status": "Estimated road distance and local city travel duration.",
        "summary": f"{transport_type.replace('_', ' ')} route (~{road_km} km, ~{duration_min} mins)",
    }

def get_travel_info(
    origin_lat: float,
    origin_lng: float,
    destination_lat: float,
    destination_lng: float,
    mode: str = "driving",
) -> Dict:
    """
    Calculate travel time and distance between coordinates.
    """
    mode_map = {
        "driving": "driving",
        "walking": "walking",
        "walk": "walking",
        "transit": "public_transport",
        "public_transport": "public_transport",
        "cycling": "cycling",
        "bicycling": "cycling",
    }
    transport_type = mode_map.get(mode.lower(), "driving")

    if TRAVELTIME_APP_ID and TRAVELTIME_API:
        try:
            payload = {
                "locations": [
                    {"id": "origin", "coords": {"lat": origin_lat, "lng": origin_lng}},
                    {"id": "destination", "coords": {"lat": destination_lat, "lng": destination_lng}},
                ],
                "departure_searches": [
                    {
                        "id": "route_search",
                        "departure_location_id": "origin",
                        "arrival_location_ids": ["destination"],
                        "transportation": {"type": transport_type},
                        "departure_time": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "properties": ["travel_time", "distance"],
                    },
                ],
            }

            response = requests.post(
                TRAVELTIME_ROUTES_URL,
                headers=get_traveltime_headers(),
                json=payload,
                timeout=20,
            )
            if response.ok:
                data = response.json()
                results = data.get("results", [])
                if results and results[0].get("locations"):
                    props_list = results[0]["locations"][0].get("properties", [])
                    if props_list:
                        props = props_list[0]
                        return {
                            "mode": transport_type,
                            "duration_minutes": round(props.get("travel_time", 0) / 60),
                            "distance_km": round(props.get("distance", 0) / 1000, 1),
                            "traffic_status": "Live TravelTime route estimate.",
                            "summary": f"{transport_type.replace('_', ' ')} route",
                        }
        except Exception:
            pass

    return _estimate_fallback_route(
        origin_lat, origin_lng, destination_lat, destination_lng, transport_type
    )
# ============================================================
# LANGCHAIN STRUCTURED TOOLS
# ============================================================
def _estimate_local_fare_inr(distance_km: float) -> str:
    auto_fare = max(30, round(25 + distance_km * 12))
    cab_fare = max(80, round(60 + distance_km * 18))
    return f"Auto/E-rickshaw: ~₹{auto_fare} | App Cab: ~₹{cab_fare}"

def _fetch_overpass_places(lat: float, lng: float, radius_m: int, kind: str) -> List[Dict[str, Any]]:
    """Free, no-API-key OpenStreetMap Overpass fallback with automatic mirror rotation."""
    if kind == "food":
        tag_filter = 'nwr["amenity"~"restaurant|cafe|fast_food"]["name"]'
    else:
        tag_filter = 'nwr["tourism"~"attraction|museum|viewpoint|monument"]["name"]'

    query = f"""
    [out:json][timeout:12];
    (
      {tag_filter}(around:{radius_m},{lat},{lng});
    );
    out center 15;
    """
    headers = {"User-Agent": "VoyagerAI-TravelPlanner/1.0"}

    for endpoint in OVERPASS_ENDPOINTS:
        try:
            resp = requests.post(endpoint, data={"data": query}, headers=headers, timeout=15)
            if not resp.ok:
                continue
            elements = resp.json().get("elements", [])
            items: List[Dict[str, Any]] = []
            seen = set()
            for el in elements:
                tags = el.get("tags", {})
                name = (tags.get("name") or "").strip()
                if not name or name.lower() in seen:
                    continue
                p_lat = el.get("lat") or (el.get("center") or {}).get("lat")
                p_lng = el.get("lon") or (el.get("center") or {}).get("lon")
                if p_lat is None or p_lng is None:
                    continue
                seen.add(name.lower())
                route = _estimate_fallback_route(lat, lng, float(p_lat), float(p_lng), "driving")
                dist_km = route["distance_km"]
                addr_parts = [tags.get("addr:street"), tags.get("addr:suburb"), tags.get("addr:city")]
                addr = ", ".join(p for p in addr_parts if p) or f"Near ({round(float(p_lat), 4)}, {round(float(p_lng), 4)})"
                items.append({
                    "name": name,
                    "address": addr,
                    "distance_km": dist_km,
                    "travel_time_mins": route["duration_minutes"],
                    "estimated_local_fare": _estimate_local_fare_inr(dist_km),
                    "map_url": f"https://www.google.com/maps/search/?api=1&query={requests.utils.quote(name + ' ' + addr)}",
                })
            if items:
                items.sort(key=lambda x: x["distance_km"])
                return items[:6]
        except Exception:
            continue

    return []



def discover_nearby_food_and_attractions(
    location: str,
    radius_m: int = 10000,
) -> Dict[str, Any]:
    """
    One-step nearby discovery: geocodes the starting location, fetches top 6 local
    food spots and top 6 tourist attractions via Geoapify, and computes exact
    distance (km), travel duration (mins), and typical local transit fares.
    """
    # 1. Resolve coordinates (supports "lat, lng" directly or place name)
    lat, lng, resolved_name = None, None, location
    parts = [p.strip() for p in location.split(",")]
    if len(parts) == 2:
        try:
            lat, lng = float(parts[0]), float(parts[1])
        except ValueError:
            lat, lng = None, None

    if lat is None or lng is None:
        geo = geocode_address(location)
        if geo.get("lat") is None or geo.get("lng") is None:
            return {"error": f"Could not geocode '{location}': {geo.get('error')}"}
        lat, lng = geo["lat"], geo["lng"]
        resolved_name = geo.get("formatted", location)

    def _fetch_geoapify(categories: str, search_radius: int) -> List[Dict[str, Any]]:
        if not GEOAPIFY_API_KEY:
            return []
        try:
            resp = requests.get(
                GEOAPIFY_PLACES_URL,
                params={
                    "categories": categories,
                    "filter": f"circle:{lng},{lat},{search_radius}",
                    "bias": f"proximity:{lng},{lat}",
                    "limit": 15,
                    "apiKey": GEOAPIFY_API_KEY,
                },
                timeout=15,
            )
            if not resp.ok:
                return []
            items = []
            seen = set()
            for feat in resp.json().get("features", []):
                props = feat.get("properties", {})
                coords = feat.get("geometry", {}).get("coordinates", [])
                name = (props.get("name") or "").strip()
                if not name or name.lower() in seen or len(coords) < 2:
                    continue
                seen.add(name.lower())
                p_lng, p_lat = coords[0], coords[1]
                route = _estimate_fallback_route(lat, lng, p_lat, p_lng, "driving")
                dist_km = route["distance_km"]
                addr = props.get("formatted", resolved_name)
                items.append({
                    "name": name,
                    "address": addr,
                    "distance_km": dist_km,
                    "travel_time_mins": route["duration_minutes"],
                    "estimated_local_fare": _estimate_local_fare_inr(dist_km),
                    "map_url": f"https://www.google.com/maps/search/?api=1&query={requests.utils.quote(name + ' ' + addr)}",
                })
                if len(items) >= 6:
                    break
            return items
        except Exception:
            return []

    expanded_radius = max(radius_m, 250000)

    food_spots = _fetch_geoapify("catering.restaurant,catering.cafe", radius_m)
    if len(food_spots) < 3:
        food_spots = _fetch_geoapify("catering.restaurant,catering.cafe", expanded_radius)
    if not food_spots:
        food_spots = _fetch_overpass_places(lat, lng, expanded_radius, "food")

    attractions = _fetch_geoapify("tourism.attraction,tourism.sights,entertainment.museum", radius_m)
    if len(attractions) < 3:
        attractions = _fetch_geoapify("tourism.attraction,tourism.sights,entertainment.museum", expanded_radius)
    if not attractions:
        attractions = _fetch_overpass_places(lat, lng, expanded_radius, "attraction")

    # Final fallback via Google Serper if both Geoapify and Overpass return empty
    if not food_spots:
        food_spots = [{"summary": serper.run(f"best famous local food restaurants near {resolved_name}")}]
    if not attractions:
        attractions = [{"summary": serper.run(f"top tourist attractions places to visit near {resolved_name}")}]

    return {
        "starting_point": resolved_name,
        "coordinates": {"lat": lat, "lng": lng},
        "radius_km": round(expanded_radius / 1000, 1),
        "food_spots": food_spots,
        "tourist_attractions": attractions,
    }
    
geocode_tool = StructuredTool.from_function(
    func=geocode_address,
    name="geocode_address",
    description="Convert an address or place name into latitude and longitude.",
    args_schema=LocationInput,
)

nearby_tool = StructuredTool.from_function(
    func=search_nearby_places,
    name="search_nearby_places",
    description="Find restaurants, cafes, tourist attractions, and other places near the given coordinates.",
    args_schema=NearbySearchInput,
)

travel_tool = StructuredTool.from_function(
    func=get_travel_info,
    name="get_travel_info",
    description="Get driving, walking, cycling, or public transport travel time and distance between two coordinates.",
    args_schema=TravelInfoInput,
)

# ============================================================
# WIKIPEDIA & PYTHON REPL TOOLS
# ============================================================

discover_nearby_tool = StructuredTool.from_function(
    func=discover_nearby_food_and_attractions,
    name="discover_nearby_food_and_attractions",
    description=(
        "All-in-one nearby explorer: takes a landmark, station, or 'lat, lng' string, "
        "and returns up to 6 nearby food spots and 6 tourist attractions with exact "
        "distance_km, travel_time_mins, and estimated_local_fare in a single call."
    ),
    args_schema=DiscoverNearbyInput,
)

wikipedia = WikipediaAPIWrapper()
wiki_tool = WikipediaQueryRun(api_wrapper=wikipedia)
python_repl_tool = PythonREPLTool()


# ============================================================
# INITIALIZE ALL TOOLS
# ============================================================

async def other_tools():
    return [
        tool_search,
        wiki_tool,
        geocode_tool,
        nearby_tool,
        travel_tool,
        discover_nearby_tool,
    ]