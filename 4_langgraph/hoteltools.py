import os
from datetime import date
from typing import Dict, List, Any, Optional

import requests
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_core.tools import StructuredTool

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


def _find_rate_rows(provider_record: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []

    rate_per_night = provider_record.get("rate_per_night")
    if isinstance(rate_per_night, dict):
        rows.append(rate_per_night)

    details = provider_record.get("_property_details_response") or {}
    prices = details.get("prices") or []
    if isinstance(prices, list):
        for price in prices:
            if isinstance(price, dict):
                rows.append(price)

    rate_plans = details.get("rate_plans") or provider_record.get("rate_plans") or []
    if isinstance(rate_plans, list):
        for plan in rate_plans:
            if isinstance(plan, dict):
                rows.append(plan)

    return rows


def _extract_hotel_cancellation(provider_record: Dict[str, Any]) -> Dict[str, Any]:
    candidates = _find_rate_rows(provider_record)
    if not candidates:
        return {
            "free_cancellation": None,
            "free_cancellation_until_date": None,
            "free_cancellation_until_time": None,
            "cancellation_policy": None,
            "cancellation_data_status": "not_returned_by_provider",
        }

    row = max(
        candidates,
        key=lambda item: sum(
            item.get(k) is not None
            for k in (
                "free_cancellation",
                "free_cancellation_until_date",
                "free_cancellation_until_time",
                "cancellation_policy",
            )
        ),
    )

    has_policy = any(
        row.get(k) is not None
        for k in (
            "free_cancellation",
            "free_cancellation_until_date",
            "free_cancellation_until_time",
            "cancellation_policy",
        )
    )

    return {
        "free_cancellation": row.get("free_cancellation"),
        "free_cancellation_until_date": row.get("free_cancellation_until_date"),
        "free_cancellation_until_time": row.get("free_cancellation_until_time"),
        "cancellation_policy": row.get("cancellation_policy"),
        "cancellation_data_status": "returned_by_provider" if has_policy else "not_returned_by_provider",
    }


def _extract_breakfast(provider_record: Dict[str, Any]) -> Dict[str, Any]:
    amenities = provider_record.get("amenities") or []
    amenity_matches = [x for x in amenities if "breakfast" in str(x).lower()]

    rate_rows = _find_rate_rows(provider_record)
    included_values = [
        row.get("breakfast_included")
        for row in rate_rows
        if row.get("breakfast_included") is not None
    ]

    if True in included_values:
        included = True
    elif False in included_values:
        included = False
    else:
        included = None

    return {
        "breakfast_included": included,
        "breakfast_amenity_details": amenity_matches,
        "breakfast_data_status": (
            "returned_by_provider"
            if included is not None or amenity_matches
            else "not_returned_by_provider"
        ),
    }


class HotelSearchInput(BaseModel):
    location: str = Field(description="City, area or hotel destination")
    checkin_date: str = Field(description="Check-in date in YYYY-MM-DD format")
    checkout_date: str = Field(description="Check-out date in YYYY-MM-DD format")
    adults: int = Field(default=2, ge=1)
    children: int = Field(default=0, ge=0)
    children_ages: List[int] = Field(default_factory=list)
    currency: str = Field(default="INR")
    breakfast_required: bool = Field(default=False)
    free_cancellation_only: bool = Field(default=False)
    min_price: Optional[int] = None
    max_price: Optional[int] = None
    fetch_property_details: bool = Field(
        default=True,
        description="Fetch per-property rate details to retrieve cancellation cutoffs (makes extra SerpApi calls).",
    )
    max_property_detail_lookups: int = Field(default=5, ge=0, le=20)


def search_hotel_fares(
    location: str,
    checkin_date: str,
    checkout_date: str,
    adults: int = 2,
    children: int = 0,
    children_ages: Optional[List[int]] = None,
    currency: str = "INR",
    breakfast_required: bool = False,
    free_cancellation_only: bool = False,
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    fetch_property_details: bool = True,
    max_property_detail_lookups: int = 5,
) -> List[Dict[str, Any]]:
    try:
        checkin = _validate_iso_date(checkin_date, "checkin_date")
        checkout = _validate_iso_date(checkout_date, "checkout_date")
        if checkout <= checkin:
            raise ValueError("checkout_date must be after checkin_date")
        if adults < 1 or children < 0:
            raise ValueError("adults must be >= 1 and children must be >= 0")

        children_ages = children_ages or []
        if len(children_ages) != children:
            raise ValueError("Provide exactly one age for each child")
        if any(age < 0 or age > 17 for age in children_ages):
            raise ValueError("Child ages must be between 0 and 17")
        if min_price is not None and max_price is not None and min_price > max_price:
            raise ValueError("min_price cannot exceed max_price")

        params: Dict[str, Any] = {
            "engine": "google_hotels",
            "q": location,
            "check_in_date": checkin_date,
            "check_out_date": checkout_date,
            "adults": adults,
            "children": children,
            "currency": currency.upper(),
            "gl": "in",
            "hl": "en",
        }
        if children_ages:
            params["children_ages"] = ",".join(str(age) for age in children_ages)
        if min_price is not None:
            params["min_price"] = min_price
        if max_price is not None:
            params["max_price"] = max_price
        if free_cancellation_only:
            params["free_cancellation"] = "true"

        payload = _serpapi_request(params)
        properties = payload.get("properties", [])
        output: List[Dict[str, Any]] = []
        detail_lookups = 0

        for property_data in properties:
            provider_record = dict(property_data)
            property_token = property_data.get("property_token")

            if (
                fetch_property_details
                and property_token
                and detail_lookups < max_property_detail_lookups
            ):
                detail_lookups += 1
                try:
                    details = _serpapi_request(
                        {
                            "engine": "google_hotels",
                            "property_token": property_token,
                            "check_in_date": checkin_date,
                            "check_out_date": checkout_date,
                            "adults": adults,
                            "children": children,
                            "currency": currency.upper(),
                            "gl": "in",
                            "hl": "en",
                        }
                    )
                    provider_record["_property_details_response"] = details
                except requests.RequestException as exc:
                    provider_record["_property_details_lookup_error"] = str(exc)

            cancellation = _extract_hotel_cancellation(provider_record)
            breakfast = _extract_breakfast(provider_record)

            if free_cancellation_only and cancellation.get("free_cancellation") is not True:
                continue
            if breakfast_required and breakfast.get("breakfast_included") is not True:
                continue

            rate_per_night = property_data.get("rate_per_night") or {}
            total_rate = property_data.get("total_rate") or {}

            output.append(
                {
                    "provider": "SerpApi / Google Hotels",
                    "hotel_name": property_data.get("name"),
                    "hotel_class": property_data.get("extracted_hotel_class"),
                    "rating": property_data.get("overall_rating"),
                    "reviews_count": property_data.get("reviews"),
                    "price_per_night": rate_per_night.get("extracted_lowest"),
                    "total_price": total_rate.get("extracted_lowest"),
                    "currency": currency.upper(),
                    "check_in_time": property_data.get("check_in_time"),
                    "check_out_time": property_data.get("check_out_time"),
                    "booking_platform_rates": (
                        provider_record.get("_property_details_response") or {}
                    ).get("prices"),
                    "booking_url": property_data.get("link"),
                    "property_token": property_token,
                    **breakfast,
                    **cancellation,
                    "refund_amount": None,
                    "refund_data_status": "not_returned_by_provider",
                    "provider_property_data": property_data,
                    "provider_detail_data": provider_record.get("_property_details_response"),
                    "property_details_lookup_error": provider_record.get(
                        "_property_details_lookup_error"
                    ),
                }
            )

        return output or [{"message": "No hotel properties matched the requested filters."}]

    except requests.RequestException as exc:
        return [{"error": f"SerpApi hotel request failed: {exc}"}]
    except Exception as exc:
        return [{"error": f"Hotel search failed: {exc}"}]


def get_hotel_tool() -> StructuredTool:
    """Create and return the hotel search tool."""
    hotel_tool = StructuredTool.from_function(
        func=search_hotel_fares,
        name="search_hotel_fares",
        description=(
            "Search hotels and return details including price, cancellation policy, "
            "and complimentary breakfast information."
        ),
        args_schema=HotelSearchInput,
    )
    return hotel_tool