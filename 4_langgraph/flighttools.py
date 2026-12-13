import os
from datetime import date
from typing import Dict, List, Any, Optional

import requests
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_core.tools import StructuredTool

from traveltools import geocode_address, search_nearby_places

load_dotenv(override=True)

SERPAPI_API_KEY = os.getenv("SERPAPI_API_KEY")
SERPAPI_URL = "https://serpapi.com/search.json"
REQUEST_TIMEOUT = 30


def _validate_iso_date(value: str, field_name: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must use YYYY-MM-DD format") from exc


def _serpapi_request(params: Dict[str, Any]) -> Dict[str, Any]:
    if not SERPAPI_API_KEY:
        raise ValueError("SERPAPI_API_KEY is missing")
    request_params = dict(params)
    request_params["api_key"] = SERPAPI_API_KEY
    response = requests.get(SERPAPI_URL, params=request_params, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    payload = response.json()
    if payload.get("error"):
        raise RuntimeError(payload["error"])
    return payload

def _resolve_airport(place_name: str, radius_m: int = 100000) -> Dict[str, Any]:
    """
    Convert a city or place name into the best nearby airport with its 3-letter IATA code.
    1. Queries SerpApi Google Flights Autocomplete directly for exact IATA codes.
    2. Falls back to geocoding the place -> finding nearest airport via Geoapify -> querying autocomplete for that airport's IATA.
    """
    cleaned_place = place_name.strip()
    if not cleaned_place:
        return {"error": "Place name cannot be empty."}

    def _lookup_serpapi_iata(query: str) -> Optional[Dict[str, Any]]:
        try:
            payload = _serpapi_request({
                "engine": "google_flights_autocomplete",
                "q": query,
                "hl": "en",
                "exclude_regions": "true",
            })
            suggestions = payload.get("suggestions", [])
            for item in suggestions:
                airports = item.get("airports", [])
                if airports:
                    top_airport = airports[0]
                    iata = top_airport.get("id")
                    if iata and len(iata) == 3 and iata.isalpha():
                        return {
                            "place_name": place_name,
                            "airport_name": top_airport.get("name"),
                            "iata_code": iata.upper(),
                            "city": top_airport.get("city") or item.get("name"),
                            "distance": top_airport.get("distance"),
                        }
        except Exception:
            pass
        return None

    # Step 1: Direct lookup (handles major cities, airports, and metro areas like "Delhi", "Mumbai", "New York")
    direct_match = _lookup_serpapi_iata(cleaned_place)
    if direct_match:
        return direct_match

    # Step 2: Fallback for smaller towns/landmarks without direct autocomplete matches
    geo = geocode_address(cleaned_place)
    if geo.get("error") or geo.get("lat") is None:
        return {"error": f"Could not geocode '{place_name}': {geo.get('error')}"}

    airports = search_nearby_places(
        lat=geo["lat"],
        lng=geo["lng"],
        query="airport",
        radius_m=radius_m,
    )

    if not airports or airports[0].get("error"):
        return {
            "error": f"No airport found near '{place_name}'",
            "geocoded": geo,
        }

    # Try resolving the IATA code using the nearest airport's name or address
    for candidate in airports[:3]:
        airport_name = candidate.get("name", "")
        if airport_name and airport_name != "Unknown":
            resolved = _lookup_serpapi_iata(airport_name)
            if resolved:
                resolved["lat"] = candidate.get("lat")
                resolved["lng"] = candidate.get("lng")
                resolved["distance_m"] = candidate.get("distance_m")
                resolved["geocoded_location"] = geo.get("formatted")
                return resolved

    return {
        "error": f"Found nearby airport '{airports[0].get('name')}' for '{place_name}', but could not resolve its 3-letter IATA code.",
        "geocoded": geo,
    }


class FlightSearchInput(BaseModel):
    origin: str = Field(description="Origin IATA airport code, e.g. DEL")
    destination: str = Field(description="Destination IATA airport code, e.g. BOM")
    departure_date: str = Field(description="Departure date in YYYY-MM-DD format")
    adults: int = Field(default=1, ge=1)
    children: int = Field(default=0, ge=0)
    return_date: Optional[str] = Field(
        default=None, description="Optional return date in YYYY-MM-DD format"
    )
    currency: str = Field(default="INR")


def search_flight_fares(
    origin: str,
    destination: str,
    departure_date: str,
    adults: int = 1,
    children: int = 0,
    return_date: Optional[str] = None,
    currency: str = "INR",
) -> List[Dict[str, Any]]:
    try:
        depart = _validate_iso_date(departure_date, "departure_date")
        if adults < 1 or children < 0:
            raise ValueError("adults must be >= 1 and children must be >= 0")
        if return_date:
            ret = _validate_iso_date(return_date, "return_date")
            if ret < depart:
                raise ValueError("return_date cannot be earlier than departure_date")

        params: Dict[str, Any] = {
            "engine": "google_flights",
            "departure_id": origin.upper(),
            "arrival_id": destination.upper(),
            "outbound_date": departure_date,
            "adults": adults,
            "children": children,
            "currency": currency.upper(),
            "hl": "en",
            "gl": "in",
            "type": "1" if return_date else "2",  # 1 = round trip, 2 = one way
            "sort_by": "2",
        }
        if return_date:
            params["return_date"] = return_date

        payload = _serpapi_request(params)
        offers = payload.get("best_flights", []) + payload.get("other_flights", [])
        results: List[Dict[str, Any]] = []

        for offer in offers:
            segments = []
            for segment in offer.get("flights", []):
                dep = segment.get("departure_airport") or {}
                arr = segment.get("arrival_airport") or {}
                segments.append(
                    {
                        "airline": segment.get("airline"),
                        "flight_number": segment.get("flight_number"),
                        "departure_airport": dep.get("id"),
                        "departure_airport_name": dep.get("name"),
                        "departure_time": dep.get("time"),
                        "arrival_airport": arr.get("id"),
                        "arrival_airport_name": arr.get("name"),
                        "arrival_time": arr.get("time"),
                        "duration_minutes": segment.get("duration"),
                        "travel_class": segment.get("travel_class"),
                        "extensions": segment.get("extensions", []),
                    }
                )

            cancellation_policy = offer.get("cancellation_policy")
            refund_amount = offer.get("refund_amount")

            results.append(
                {
                    "provider": "SerpApi / Google Flights",
                    "trip_type": "round_trip" if return_date else "one_way",
                    "departure_date": departure_date,
                    "return_date": return_date,
                    "price": offer.get("price"),
                    "currency": currency.upper(),
                    "total_duration_minutes": offer.get("total_duration"),
                    "layovers": offer.get("layovers", []),
                    "segments": segments,
                    "booking_token": offer.get("booking_token"),
                    "cancellation_policy": cancellation_policy,
                    "refund_amount": refund_amount,
                    "cancellation_data_status": (
                        "returned_by_provider"
                        if cancellation_policy is not None
                        else "not_returned_by_provider"
                    ),
                    "refund_data_status": (
                        "returned_by_provider"
                        if refund_amount is not None
                        else "not_returned_by_provider"
                    ),
                    "raw_provider_offer": offer,
                }
            )

        results.sort(
            key=lambda item: item["price"]
            if isinstance(item.get("price"), (int, float))
            else float("inf")
        )
        for index, item in enumerate(results):
            item["cheapest_in_returned_results"] = index == 0

        return results or [
            {"message": "No flight offers returned by SerpApi for the requested search."}
        ]

    except requests.RequestException as exc:
        return [{"error": f"SerpApi flight request failed: {exc}"}]
    except Exception as exc:
        return [{"error": f"Flight search failed: {exc}"}]

class SmartFlightSearchInput(BaseModel):
    origin_place: str = Field(description="Origin city or place name (e.g. Delhi, Bangalore)")
    destination_place: str = Field(description="Destination city or place name (e.g. Mumbai, Goa)")
    departure_date: str = Field(description="Departure date in YYYY-MM-DD format")
    return_date: Optional[str] = Field(default=None, description="Optional return date")
    adults: int = Field(default=1, ge=1)
    children: int = Field(default=0, ge=0)
    currency: str = Field(default="INR")


def smart_search_flight_fares(
    origin_place: str,
    destination_place: str,
    departure_date: str,
    return_date: Optional[str] = None,
    adults: int = 1,
    children: int = 0,
    currency: str = "INR",
) -> Dict[str, Any]:
    """
    Fully automatic flight search.
    Accepts place names → resolves airports → searches flights.
    """

    # 1. Resolve origin airport
    origin_airport = _resolve_airport(origin_place)
    if origin_airport.get("error"):
        return {"error": f"Origin resolution failed: {origin_airport['error']}"}

    # 2. Resolve destination airport
    dest_airport = _resolve_airport(destination_place)
    if dest_airport.get("error"):
        return {"error": f"Destination resolution failed: {dest_airport['error']}"}

    origin_iata = origin_airport.get("iata_code")
    dest_iata = dest_airport.get("iata_code")

    if not origin_iata:
        return {
            "error": f"Could not find IATA code for origin: {origin_place}",
            "resolved_origin": origin_airport,
        }
    if not dest_iata:
        return {
            "error": f"Could not find IATA code for destination: {destination_place}",
            "resolved_destination": dest_airport,
        }

    # 3. Search flights
    flights = search_flight_fares(
        origin=origin_iata,
        destination=dest_iata,
        departure_date=departure_date,
        return_date=return_date,
        adults=adults,
        children=children,
        currency=currency,
    )

    return {
        "origin_resolved": origin_airport,
        "destination_resolved": dest_airport,
        "origin_iata": origin_iata,
        "destination_iata": dest_iata,
        "flights": flights,
    }




def get_flight_tool() -> StructuredTool:
    """Create and return the flight search tool."""
    flight_tool = StructuredTool.from_function(
        func=search_flight_fares,
        name="search_flight_fares",
        description=(
            "Search flights and return details including price, "
            "cancellation policy, and best available deals."
        ),
        args_schema=FlightSearchInput,
    )
    return flight_tool

def get_smart_flight_tool() -> StructuredTool:
    """High-level tool using place names (recommended)"""
    smart_flight_search= StructuredTool.from_function(
        func=smart_search_flight_fares,
        name="smart_search_flight_fares",
        description=(
            "Search flights using city or place names (e.g. Delhi to Mumbai). "
            "Automatically resolves airports and IATA codes."
        ),
        args_schema=SmartFlightSearchInput,
    )
    return smart_flight_search