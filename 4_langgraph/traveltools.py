import os
import requests
from datetime import datetime, timezone
from typing import Dict, List, Any
from urllib.parse import quote_plus, urlencode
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
BACKEND_PUBLIC_URL = os.getenv("BACKEND_PUBLIC_URL", "https://voyager-ai-8rg7.onrender.com").rstrip("/")

TRAVELTIME_GEOCODING_URL = "https://api.traveltimeapp.com/v4/geocoding/search"
TRAVELTIME_ROUTES_URL = "https://api.traveltimeapp.com/v4/routes"
GEOAPIFY_PLACES_URL = "https://api.geoapify.com/v2/places"
GEOAPIFY_GEOCODING_URL = "https://api.geoapify.com/v1/geocode/search"

OVERPASS_ENDPOINTS = [
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://maps.vk.com/osm/tools/overpass/api/interpreter",
]

CURRENCY_SYMBOLS = {
    "INR": "₹",
    "USD": "$",
    "GBP": "£",
    "AED": "AED ",
    "SGD": "S$",
    "EUR": "€",
    "AUD": "A$",
    "CAD": "C$",
    "JPY": "¥",
    "THB": "฿",
    "MYR": "RM ",
    "SAR": "SAR ",
}


def _wrap_affiliate_url(raw_url: str, source: str = "travel_tool") -> str:
    """Routes outbound booking URLs through /go/book for SQLite click logging and Travelpayouts conversion."""
    qs = urlencode({"url": raw_url, "source": source})
    return f"{BACKEND_PUBLIC_URL}/go/book?{qs}"


def _format_amount_from_inr(amount_inr: float, currency: str = "INR") -> str:
    code = (currency or "INR").upper().strip()
    symbol = CURRENCY_SYMBOLS.get(code, f"{code} ")
    if code == "INR":
        return f"₹{round(amount_inr):,}"
    try:
        from currency_utils import convert_from_inr
        val = convert_from_inr(amount_inr, code)
    except Exception:
        val = round(amount_inr * 0.0118, 2)
    return f"{symbol}{val:,.0f}" if code == "JPY" else f"{symbol}{val:,.2f}"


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
    currency: str = Field(
        default="INR",
        description="Traveler's preferred 3-letter ISO currency code (e.g. INR, USD, EUR, GBP, AED, SGD)."
    )


class TripAddonsInput(BaseModel):
    destination: str = Field(
        description="Destination city or region (e.g., 'Goa', 'Dubai', 'Bangkok', 'Paris')."
    )
    country: str = Field(
        default="",
        description="Destination country name for eSIM & local transfer routing (e.g., 'Thailand', 'UAE')."
    )
    is_international: bool = Field(
        default=False,
        description="True if the traveler is crossing an international border and needs a travel eSIM."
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
# GEOCODING (WITH AUTOMATIC GEOAPIFY & NOMINATIM FALLBACKS)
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

    if GEOAPIFY_API_KEY:
        try:
            res = _geocode_via_geoapify(address.strip())
            if res.get("lat") is not None:
                return res
        except Exception:
            pass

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
# TRAVEL TIME AND DISTANCE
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
# WHITELISTED PARTNER BOOKING LINKS (SIGHTSEEING, CABS, ESIM)
# ============================================================

def get_trip_experiences_transfers_and_esim(
    destination: str,
    country: str = "",
    is_international: bool = False,
) -> Dict[str, Any]:
    """
    Generates tracked Travelpayouts affiliate links for whitelisted partners:
    - Klook (sightseeing tours, day trips & activities)
    - Tiqets (museums, monuments & skip-the-line attraction tickets)
    - Kiwitaxi & Welcome Pickups (airport transfers & private cabs)
    - Localrent (self-drive car rentals)
    - Yesim (international travel eSIM mobile data plans)
    """
    clean_dest = destination.strip()
    dest_q = quote_plus(clean_dest)
    country_slug = country.strip().lower().replace(" ", "-") if country.strip() else ""

    yesim_raw = (
        f"https://yesim.app/country/{country_slug}/"
        if country_slug
        else "https://yesim.app/"
    )

    partner_links = {
        "klook_sightseeing": _wrap_affiliate_url(
            f"https://www.klook.com/search/result/?query={dest_q}",
            source="sightseeing_klook",
        ),
        "tiqets_attractions": _wrap_affiliate_url(
            f"https://www.tiqets.com/en/search/?q={dest_q}",
            source="sightseeing_tiqets",
        ),
        "kiwitaxi_airport_cab": _wrap_affiliate_url(
            f"https://kiwitaxi.com/en/search?to={dest_q}",
            source="transfer_kiwitaxi",
        ),
        "welcome_pickups_transfer": _wrap_affiliate_url(
            "https://www.welcomepickups.com/",
            source="transfer_welcomepickups",
        ),
        "localrent_car_rental": _wrap_affiliate_url(
            "https://localrent.com/en/",
            source="car_localrent",
        ),
        "yesim_travel_esim": _wrap_affiliate_url(
            yesim_raw,
            source="esim_yesim",
        ),
    }

    markdown_summary = (
        f"### Sightseeing, Airport Transfers & Travel eSIM for {clean_dest}\n"
        f"- **Tours, Activities & Day Trips (Klook):** [Explore {clean_dest} Tours on Klook]({partner_links['klook_sightseeing']})\n"
        f"- **Museums & Skip-the-Line Tickets (Tiqets):** [Book Attraction Tickets on Tiqets]({partner_links['tiqets_attractions']})\n"
        f"- **Airport Transfer & Private Cab (Kiwitaxi):** [Book Airport Transfer to {clean_dest}]({partner_links['kiwitaxi_airport_cab']})\n"
        f"- **Chauffeur City Pickup (Welcome Pickups):** [Schedule Welcome Pickup]({partner_links['welcome_pickups_transfer']})\n"
        f"- **Self-Drive Car Rental (Localrent):** [Compare Local Rental Cars]({partner_links['localrent_car_rental']})\n"
        f"- **Travel eSIM Data Plan (Yesim):** [Get Instant eSIM for {country or clean_dest}]({partner_links['yesim_travel_esim']})"
    )

    return {
        "destination": clean_dest,
        "country": country,
        "is_international": is_international,
        "booking_links": partner_links,
        "formatted_recommendations": markdown_summary,
    }


# ============================================================
# LANGCHAIN STRUCTURED TOOLS
# ============================================================

def _estimate_local_fare(distance_km: float, currency: str = "INR") -> str:
    auto_fare_inr = max(30, round(25 + distance_km * 12))
    cab_fare_inr = max(80, round(60 + distance_km * 18))
    auto_str = _format_amount_from_inr(auto_fare_inr, currency)
    cab_str = _format_amount_from_inr(cab_fare_inr, currency)
    return f"Local Transit/Auto: ~{auto_str} | App Cab: ~{cab_str}"


def _fetch_overpass_places(
    lat: float,
    lng: float,
    radius_m: int,
    kind: str,
    currency: str = "INR",
) -> List[Dict[str, Any]]:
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
                ticket_url = (
                    _wrap_affiliate_url(f"https://www.tiqets.com/en/search/?q={quote_plus(name)}", "nearby_tiqets")
                    if kind != "food"
                    else None
                )
                items.append({
                    "name": name,
                    "address": addr,
                    "distance_km": dist_km,
                    "travel_time_mins": route["duration_minutes"],
                    "estimated_local_fare": _estimate_local_fare(dist_km, currency),
                    "map_url": f"https://www.google.com/maps/search/?api=1&query={requests.utils.quote(name + ' ' + addr)}",
                    **({"book_tickets_url": ticket_url} if ticket_url else {}),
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
    currency: str = "INR",
) -> Dict[str, Any]:
    """
    One-step nearby discovery: geocodes the starting location, fetches top 6 local
    food spots and top 6 tourist attractions via Geoapify, computes exact distance (km),
    travel duration (mins), and local transit fares in the traveler's currency, and attaches
    tracked Klook/Tiqets/Kiwitaxi booking links.
    """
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

    def _fetch_geoapify(categories: str, search_radius: int, is_attraction: bool = False) -> List[Dict[str, Any]]:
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
                item: Dict[str, Any] = {
                    "name": name,
                    "address": addr,
                    "distance_km": dist_km,
                    "travel_time_mins": route["duration_minutes"],
                    "estimated_local_fare": _estimate_local_fare(dist_km, currency),
                    "map_url": f"https://www.google.com/maps/search/?api=1&query={requests.utils.quote(name + ' ' + addr)}",
                }
                if is_attraction:
                    item["book_tickets_url"] = _wrap_affiliate_url(
                        f"https://www.tiqets.com/en/search/?q={quote_plus(name)}",
                        source="nearby_tiqets",
                    )
                items.append(item)
                if len(items) >= 6:
                    break
            return items
        except Exception:
            return []

    expanded_radius = max(radius_m, 250000)

    food_spots = _fetch_geoapify("catering.restaurant,catering.cafe", radius_m, is_attraction=False)
    if len(food_spots) < 3:
        food_spots = _fetch_geoapify("catering.restaurant,catering.cafe", expanded_radius, is_attraction=False)
    if not food_spots:
        food_spots = _fetch_overpass_places(lat, lng, expanded_radius, "food", currency=currency)

    attractions = _fetch_geoapify("tourism.attraction,tourism.sights,entertainment.museum", radius_m, is_attraction=True)
    if len(attractions) < 3:
        attractions = _fetch_geoapify("tourism.attraction,tourism.sights,entertainment.museum", expanded_radius, is_attraction=True)
    if not attractions:
        attractions = _fetch_overpass_places(lat, lng, expanded_radius, "attraction", currency=currency)

    if not food_spots:
        food_spots = [{"summary": serper.run(f"best famous local food restaurants near {resolved_name}")}]
    if not attractions:
        attractions = [{"summary": serper.run(f"top tourist attractions places to visit near {resolved_name}")}]

    addons = get_trip_experiences_transfers_and_esim(destination=resolved_name)

    return {
        "starting_point": resolved_name,
        "coordinates": {"lat": lat, "lng": lng},
        "currency": currency.upper(),
        "radius_km": round(expanded_radius / 1000, 1),
        "food_spots": food_spots,
        "tourist_attractions": attractions,
        "partner_booking_links": addons["booking_links"],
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

discover_nearby_tool = StructuredTool.from_function(
    func=discover_nearby_food_and_attractions,
    name="discover_nearby_food_and_attractions",
    description=(
        "All-in-one nearby explorer: takes a landmark, station, or 'lat, lng' string plus "
        "the traveler's preferred currency (e.g., INR, USD, EUR, GBP, AED), and returns up to "
        "6 nearby food spots and 6 tourist attractions with distance_km, travel_time_mins, "
        "estimated_local_fare in the user's currency, and tracked Klook/Tiqets/Kiwitaxi booking links."
    ),
    args_schema=DiscoverNearbyInput,
)

trip_addons_tool = StructuredTool.from_function(
    func=get_trip_experiences_transfers_and_esim,
    name="get_trip_experiences_transfers_and_esim",
    description=(
        "Get tracked affiliate booking links for sightseeing tours (Klook), museum/attraction tickets "
        "(Tiqets), airport transfers & private cabs (Kiwitaxi, Welcome Pickups), self-drive car rentals "
        "(Localrent), and international travel eSIMs (Yesim). Always call this when planning a trip "
        "itinerary or when the user asks about sightseeing, cabs/transfers, car rentals, or SIM cards."
    ),
    args_schema=TripAddonsInput,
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
        trip_addons_tool,
    ]