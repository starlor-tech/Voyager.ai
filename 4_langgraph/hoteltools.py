import os
from datetime import date
from typing import Dict, List, Any, Optional
from urllib.parse import quote_plus, urlencode, urlparse

import requests
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_core.tools import StructuredTool

load_dotenv(override=True)

SERPAPI_API_KEY = os.getenv("SERPAPI_API_KEY")
SERPAPI_URL = "https://serpapi.com/search.json"
BACKEND_PUBLIC_URL = os.getenv("BACKEND_PUBLIC_URL", "https://voyager-ai-8rg7.onrender.com").rstrip("/")
REQUEST_TIMEOUT = 30

CURRENCY_TO_GL: Dict[str, str] = {
    "INR": "in",
    "USD": "us",
    "GBP": "uk",
    "AED": "ae",
    "SGD": "sg",
    "EUR": "de",
    "AUD": "au",
    "CAD": "ca",
    "JPY": "jp",
    "THB": "th",
    "MYR": "my",
    "SAR": "sa",
}

AFFILIATE_ENABLED_DOMAINS = (
    "booking.com",
    "agoda.com",
    "trip.com",
    "expedia.com",
    "expedia.co.in",
    "klook.com",
    "google.com",
)


def _wrap_affiliate_url(raw_url: str, source: str = "hotel_tool") -> str:
    """Routes supported outbound hotel URLs through /go/book for click logging and Travelpayouts link conversion."""
    qs = urlencode({"url": raw_url, "source": source})
    return f"{BACKEND_PUBLIC_URL}/go/book?{qs}"


def _maybe_wrap_ota_url(raw_url: str, source: str = "hotel_ota") -> str:
    parsed = urlparse(raw_url)
    host = parsed.netloc.lower()
    if any(domain in host for domain in AFFILIATE_ENABLED_DOMAINS):
        return _wrap_affiliate_url(raw_url, source=source)
    return raw_url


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
    for price in details.get("prices") or []:
        if isinstance(price, dict):
            rows.append(price)

    for plan in details.get("rate_plans") or provider_record.get("rate_plans") or []:
        if isinstance(plan, dict):
            rows.append(plan)

    return rows


def _extract_hotel_cancellation(provider_record: Dict[str, Any]) -> Dict[str, Any]:
    candidates = _find_rate_rows(provider_record)
    if not candidates:
        return {
            "free_cancellation": None,
            "cancellation_policy": "Check booking platform",
        }

    row = max(
        candidates,
        key=lambda item: sum(
            item.get(k) is not None
            for k in (
                "free_cancellation",
                "free_cancellation_until_date",
                "cancellation_policy",
            )
        ),
    )

    return {
        "free_cancellation": row.get("free_cancellation"),
        "free_cancellation_until": row.get("free_cancellation_until_date"),
        "cancellation_policy": row.get("cancellation_policy"),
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
        included = True if amenity_matches else None

    return {
        "breakfast_included": included,
        "breakfast_notes": amenity_matches[:2],
    }


def _build_verified_hotel_links(
    hotel_name: str,
    location: str,
    checkin_date: str,
    checkout_date: str,
    adults: int,
    children: int,
    children_ages: List[int],
    currency: str,
    raw_provider_link: Optional[str] = None,
) -> Dict[str, str]:
    """
    Generate clean, pre-encoded hotel search URLs wrapped in /go/book:
    - Klook Hotels (immediately whitelisted & earning today)
    - Booking.com & Agoda (automatically upgrade once brand review clears)
    - Google Hotels fallback
    """
    curr_upper = (currency or "INR").upper()
    search_term = quote_plus(f"{hotel_name} {location}".strip())
    city_only_term = quote_plus(location.strip())
    age_params = "".join(f"&age={age}" for age in children_ages)

    klook_hotels_raw = (
        f"https://www.klook.com/hotels/search/"
        f"?keyword={search_term}"
        f"&check_in={checkin_date}"
        f"&check_out={checkout_date}"
        f"&adult_num={adults}"
        f"&child_num={children}"
    )

    booking_com_raw = (
        f"https://www.booking.com/searchresults.html"
        f"?ss={search_term}"
        f"&checkin={checkin_date}"
        f"&checkout={checkout_date}"
        f"&group_adults={adults}"
        f"&group_children={children}"
        f"{age_params}"
        f"&no_rooms=1"
        f"&selected_currency={curr_upper}"
    )

    agoda_raw = (
        f"https://www.agoda.com/search"
        f"?cityName={city_only_term}"
        f"&checkIn={checkin_date}"
        f"&checkOut={checkout_date}"
        f"&adults={adults}"
        f"&children={children}"
        f"&currency={curr_upper}"
    )

    google_hotels_raw = (
        f"https://www.google.com/travel/hotels"
        f"?q={search_term}"
        f"&checkin={checkin_date}"
        f"&checkout={checkout_date}"
        f"&adults={adults}"
        f"&curr={curr_upper}"
    )

    klook_hotels_url = _wrap_affiliate_url(klook_hotels_raw, source="hotel_klook")
    booking_com_url = _wrap_affiliate_url(booking_com_raw, source="hotel_booking")
    agoda_url = _wrap_affiliate_url(agoda_raw, source="hotel_agoda")
    google_hotels_url = _wrap_affiliate_url(google_hotels_raw, source="hotel_google")

    if isinstance(raw_provider_link, str) and raw_provider_link.strip().startswith(("http://", "https://")):
        primary_url = _maybe_wrap_ota_url(raw_provider_link.strip(), source="hotel_primary")
    else:
        primary_url = klook_hotels_url

    return {
        "booking_url": primary_url,
        "klook_hotels_url": klook_hotels_url,
        "booking_com_url": booking_com_url,
        "agoda_url": agoda_url,
        "google_hotels_url": google_hotels_url,
    }


class HotelSearchInput(BaseModel):
    location: str = Field(description="City, area, or hotel destination")
    checkin_date: str = Field(description="Check-in date in YYYY-MM-DD format")
    checkout_date: str = Field(description="Check-out date in YYYY-MM-DD format")
    adults: int = Field(default=2, ge=1)
    children: int = Field(default=0, ge=0)
    children_ages: List[int] = Field(default_factory=list)
    currency: str = Field(default="INR", description="3-letter ISO currency code matching traveler's country")
    breakfast_required: bool = Field(default=False)
    free_cancellation_only: bool = Field(default=False)
    min_price: Optional[int] = None
    max_price: Optional[int] = None
    fetch_property_details: bool = Field(
        default=False,
        description="Fetch per-property rate details when multi-OTA comparison is needed.",
    )
    max_property_detail_lookups: int = Field(default=2, ge=0, le=5)


def _clean_hotel_query(location: str) -> str:
    clean = location.strip()
    if "hotel" not in clean.lower() and "stay" not in clean.lower():
        return f"Hotels in {clean}"
    return clean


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
    fetch_property_details: bool = False,
    max_property_detail_lookups: int = 2,
) -> List[Dict[str, Any]]:
    try:
        checkin = _validate_iso_date(checkin_date, "checkin_date")
        checkout = _validate_iso_date(checkout_date, "checkout_date")
        if checkout <= checkin:
            raise ValueError("checkout_date must be after checkin_date")

        children_ages = children_ages or []
        if len(children_ages) != children:
            children_ages = [8] * children

        curr_upper = (currency or "INR").upper().strip()
        gl_code = CURRENCY_TO_GL.get(curr_upper, "in")

        base_params: Dict[str, Any] = {
            "engine": "google_hotels",
            "q": _clean_hotel_query(location),
            "check_in_date": checkin_date,
            "check_out_date": checkout_date,
            "adults": adults,
            "children": children,
            "currency": curr_upper,
            "gl": gl_code,
            "hl": "en",
        }
        if children_ages:
            base_params["children_ages"] = ",".join(str(age) for age in children_ages)

        # Attempt 1: With requested filters
        strict_params = dict(base_params)
        if min_price is not None:
            strict_params["min_price"] = min_price
        if max_price is not None:
            strict_params["max_price"] = max_price
        if free_cancellation_only:
            strict_params["free_cancellation"] = "true"

        properties: List[Dict[str, Any]] = []
        fallback_used = False

        try:
            payload = _serpapi_request(strict_params)
            properties = payload.get("properties", [])
        except Exception:
            properties = []

        # Attempt 2: Broaden search if strict filters returned 0 properties
        if not properties:
            fallback_used = True
            payload = _serpapi_request(base_params)
            properties = payload.get("properties", [])

        # Attempt 3: Simplify location to city name if still empty
        if not properties and "," in location:
            city_only = location.split(",")[0].strip()
            retry_params = dict(base_params, q=f"Hotels in {city_only}")
            payload = _serpapi_request(retry_params)
            properties = payload.get("properties", [])

        output: List[Dict[str, Any]] = []
        detail_lookups = 0

        for property_data in properties[:8]:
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
                            "currency": curr_upper,
                            "gl": gl_code,
                            "hl": "en",
                        }
                    )
                    provider_record["_property_details_response"] = details
                except requests.RequestException:
                    pass

            cancellation = _extract_hotel_cancellation(provider_record)
            breakfast = _extract_breakfast(provider_record)

            rate_per_night = property_data.get("rate_per_night") or {}
            total_rate = property_data.get("total_rate") or {}
            hotel_name = property_data.get("name") or location

            links = _build_verified_hotel_links(
                hotel_name=hotel_name,
                location=location,
                checkin_date=checkin_date,
                checkout_date=checkout_date,
                adults=adults,
                children=children,
                children_ages=children_ages,
                currency=curr_upper,
                raw_provider_link=property_data.get("link"),
            )

            platform_prices = []
            raw_prices = (provider_record.get("_property_details_response") or {}).get("prices") or []
            for p in raw_prices[:4]:
                if isinstance(p, dict):
                    p_link = p.get("link")
                    resolved_ota_link = (
                        _maybe_wrap_ota_url(p_link.strip(), source="hotel_ota")
                        if isinstance(p_link, str) and p_link.strip().startswith(("http://", "https://"))
                        else links["klook_hotels_url"]
                    )
                    platform_prices.append({
                        "source": p.get("source"),
                        "rate_per_night": (p.get("rate_per_night") or {}).get("extracted_lowest"),
                        "link": resolved_ota_link,
                    })

            output.append(
                {
                    "hotel_name": hotel_name,
                    "hotel_class": property_data.get("extracted_hotel_class"),
                    "rating": property_data.get("overall_rating"),
                    "reviews_count": property_data.get("reviews"),
                    "price_per_night": rate_per_night.get("extracted_lowest"),
                    "total_price": total_rate.get("extracted_lowest"),
                    "currency": curr_upper,
                    "booking_platform_rates": platform_prices,
                    **links,
                    "filter_relaxed_fallback": fallback_used,
                    **breakfast,
                    **cancellation,
                }
            )

        output.sort(
            key=lambda x: x["price_per_night"]
            if isinstance(x.get("price_per_night"), (int, float))
            else float("inf")
        )
        if output and isinstance(output[0].get("price_per_night"), (int, float)):
            output[0]["cheapest"] = True

        return output or [
            {
                "message": f"No live rates returned for '{location}'. Use direct search links below.",
                **_build_verified_hotel_links(
                    hotel_name="",
                    location=location,
                    checkin_date=checkin_date,
                    checkout_date=checkout_date,
                    adults=adults,
                    children=children,
                    children_ages=children_ages,
                    currency=curr_upper,
                ),
            }
        ]

    except requests.RequestException as exc:
        return [{"error": f"SerpApi hotel request failed: {exc}"}]
    except Exception as exc:
        return [{"error": f"Hotel search failed: {exc}"}]


def get_hotel_tool() -> StructuredTool:
    return StructuredTool.from_function(
        func=search_hotel_fares,
        name="search_hotel_fares",
        description=(
            "Search hotels for any city or destination in the traveler's currency and return "
            "prices, ratings, tracked Klook Hotels, Booking.com, Agoda, and Google Hotels links, "
            "cancellation policy, and breakfast details."
        ),
        args_schema=HotelSearchInput,
    )