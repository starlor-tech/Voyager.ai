# railradar_tools.py

import os
from datetime import date
from typing import Dict, Any, Optional, Tuple, List

import requests
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_core.tools import StructuredTool, StructuredTool as Tool

load_dotenv(override=True)

RAILRADAR_API_KEY = os.getenv("RAILRADAR_API_KEY")
RAILRADAR_BASE_URL = "https://api.railradar.in/v1"
RAILCORE_API_KEY = os.getenv("RAILCORE_API_KEY")
RAILCORE_BASE_URL = "https://ir.railcore.tech/v1"
REQUEST_TIMEOUT = 30

def _validate_iso_date(value: str, field_name: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must use YYYY-MM-DD format") from exc

def _railradar_request(path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if not RAILRADAR_API_KEY:
        raise ValueError("RAILRADAR_API_KEY is missing")
    response = requests.get(
        f"{RAILRADAR_BASE_URL}{path}",
        headers={
            "Authorization": f"Bearer {RAILRADAR_API_KEY}",
            "Accept": "application/json",
        },
        params=params or {},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("success") is False:
        error = payload.get("error") or {}
        raise RuntimeError(error.get("message") or str(error) or "RailRadar request failed")
    return payload

def _railcore_request(path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Call RailCore's independent read-only Indian Railways API."""
    if not RAILCORE_API_KEY:
        raise ValueError("RAILCORE_API_KEY (or RAILCORE_KEY) is missing")
    response = requests.get(
        f"{RAILCORE_BASE_URL}{path}",
        headers={"X-RailCore-Key": RAILCORE_API_KEY, "Accept": "application/json"},
        params=params or {},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("success") is False:
        error = payload.get("error") or {}
        raise RuntimeError(error.get("message") or str(error) or "RailCore request failed")
    return payload

def search_train_fares(
    source_station: str,
    destination_station: str,
    journey_date: str,
    quota_code: str = "GN",
) -> List[Dict[str, Any]]:
    """Fetch route-wide class fares from RailCore in one request.

    RailCore returns INR fare rows by train and class. The response is an
    indicative live enquiry, not a ticket booking or guaranteed final checkout
    price. The API's documented search endpoint does not take passenger count.
    """
    try:
        _validate_iso_date(journey_date, "journey_date")
        if source_station.upper() == destination_station.upper():
            raise ValueError("Source and destination stations must be different")
        payload = _railcore_request(
            "/fares/search",
            params={
                "from": source_station.upper(),
                "to": destination_station.upper(),
                "date": journey_date,
                "quota": quota_code.upper(),
            },
        )
        data = payload.get("data") or {}
        meta = payload.get("meta") or {}
        freshness = meta.get("freshness") or {}
        output: List[Dict[str, Any]] = []
        
        
        data = payload.get("data") or {}
        rows = data.get("trains") or []
        output = []
        for row in rows:
            train = row.get("train") or {}
            from_data = row.get("from") or {}
            to_data = row.get("to") or {}
            output.append({
                "provider": "RailRadar",
                "train_number": train.get("number"),
                "train_name": train.get("name"),
                "train_type": train.get("type"),
                "source_station": from_data.get("code"),
                "source_station_name": from_data.get("name"),
                "departure_time": from_data.get("departure"),
                "destination_station": to_data.get("code"),
                "destination_station_name": to_data.get("name"),
                "arrival_time": to_data.get("arrival"),
                "duration_minutes": row.get("duration"),
                "distance_km": row.get("distance"),
                "journey_date": journey_date,
                "fare": None,
                "fare_data_status": "not_returned_by_trains_between_endpoint",
                "raw_provider_result": row,
            })
        return output or [{
            "provider": "RailRadar",
            "message": "No trains were returned for this station pair and date.",
            "journey_date": journey_date,
        }]
    except requests.RequestException as exc:
        return [{"error": f"RailRadar train-route search failed: {exc}"}]
    except Exception as exc:
        return [{"error": f"Train-route search failed: {exc}"}]


# ---------------------------------------------------------------------------
# Train fares (RailCore)
# ---------------------------------------------------------------------------

def search_train_fares(
    source_station: str,
    destination_station: str,
    journey_date: str,
    quota_code: str = "GN",
) -> List[Dict[str, Any]]:
    """Fetch route-wide class fares from RailCore in one request.

    RailCore returns INR fare rows by train and class. The response is an
    indicative live enquiry, not a ticket booking or guaranteed final checkout
    price. The API's documented search endpoint does not take passenger count.
    """
    try:
        _validate_iso_date(journey_date, "journey_date")
        if source_station.upper() == destination_station.upper():
            raise ValueError("Source and destination stations must be different")
        payload = _railcore_request(
            "/fares/search",
            params={
                "from": source_station.upper(),
                "to": destination_station.upper(),
                "date": journey_date,
                "quota": quota_code.upper(),
            },
        )
        data = payload.get("data") or {}
        meta = payload.get("meta") or {}
        freshness = meta.get("freshness") or {}
        output: List[Dict[str, Any]] = []
        for train in data.get("trains") or []:
            output.append({
                "provider": "RailCore",
                "train_number": str(train.get("train_number") or ""),
                "source_station": data.get("from_station_code", source_station.upper()),
                "destination_station": data.get("to_station_code", destination_station.upper()),
                "journey_date": data.get("journey_date", journey_date),
                "quota_code": data.get("quota", quota_code.upper()),
                "fares": train.get("fares") or [],
                "fare_data_status": "returned_by_provider" if train.get("fares") else "not_returned_by_provider",
                "fare_retrieved_at": freshness.get("retrieved_at") or meta.get("timestamp"),
                "fare_freshness_mode": freshness.get("mode"),
                "provider_meta": meta,
                "raw_provider_result": train,
            })
        return output or [{
            "provider": "RailCore",
            "message": "RailCore returned no train fare rows for this station pair, date and quota.",
            "journey_date": journey_date,
            "fare_data_status": "not_returned_by_provider",
        }]
    except requests.RequestException as exc:
        return [{"error": f"RailCore train-fare request failed: {exc}"}]
    except Exception as exc:
        return [{"error": f"Train-fare search failed: {exc}"}]

# ---------- Input Schemas ----------

class TrainFareSearchInput(BaseModel):
    source_station: str = Field(description="Boarding station code, e.g. NDLS")
    destination_station: str = Field(description="Destination station code, e.g. CDG")
    journey_date: str = Field(description="Journey date in YYYY-MM-DD format")
    quota_code: str = Field(default="GN", description="Reservation quota code, e.g. GN")

class TrainLiveStatusInput(BaseModel):
    train_number: str = Field(description="Train number, e.g. 12952")
    journey_date: Optional[str] = Field(
        default=None,
        description="Train source departure date in YYYY-MM-DD format",
    )
    authoritative: bool = Field(
        default=True,
        description="Ask RailRadar to bypass its local cache",
    )

class TrainSeatAvailabilityInput(BaseModel):
    train_number: str = Field(description="Train number, e.g. 12952")
    source_station: str = Field(description="Boarding station code, e.g. MMCT")
    destination_station: str = Field(description="Destination station code, e.g. NDLS")
    journey_date: str = Field(description="Journey date in YYYY-MM-DD format")
    class_code: str = Field(description="Travel class: 1A, 2A, 3A, 3E, CC, EC, SL or 2S")
    quota_code: str = Field(default="GN", description="Quota code such as GN, TQ, PT, LD or SS")

class TrainRefundInput(BaseModel):
    pnr: str = Field(description="10-digit PNR for a ticket that has already been cancelled")

# ---------- Core Functions ----------

def get_train_live_status(
    train_number: str,
    journey_date: Optional[str] = None,
    authoritative: bool = True,
) -> Dict[str, Any]:
    try:
        if journey_date:
            _validate_iso_date(journey_date, "journey_date")

        params: Dict[str, Any] = {"authoritative": str(authoritative).lower()}
        if journey_date:
            params["date"] = journey_date

        payload = _railradar_request(f"/trains/{train_number}/live", params)
        data = payload.get("data", {})

        return {
            "provider": "RailRadar",
            "train_number": train_number,
            "journey_date": journey_date or data.get("startDate"),
            "running_status": data.get("status"),
            "delay_minutes": data.get("delayMinutes"),
            "last_updated_at": data.get("lastUpdatedAt"),
            "is_live": data.get("isLive"),
            "tracking_mode": data.get("trackingMode"),
            "current_location": data.get("currentLocation"),
            "next_halt": data.get("nextHalt"),
            "eta": data.get("eta"),
            "exceptions": data.get("exceptions", []),
            "provider_meta": payload.get("meta"),
            "raw_provider_data": data,
        }
    except requests.RequestException as exc:
        return {"error": f"RailRadar live-status request failed: {exc}"}
    except Exception as exc:
        return {"error": f"Train live-status lookup failed: {exc}"}

def get_train_seat_availability(
    train_number: str,
    source_station: str,
    destination_station: str,
    journey_date: str,
    class_code: str,
    quota_code: str = "GN",
) -> Dict[str, Any]:
    try:
        _validate_iso_date(journey_date, "journey_date")

        allowed_classes = {
            "1A", "2A", "3A", "3E", "CC", "EC", "EA", "FC",
            "SL", "2S", "VS", "CH", "SH", "VC", "EV",
        }
        if class_code.upper() not in allowed_classes:
            raise ValueError(
                f"Unsupported class_code. Allowed values: {', '.join(sorted(allowed_classes))}"
            )

        params = {
            "source": source_station.upper(),
            "destination": destination_station.upper(),
            "journeyDate": journey_date,
            "classCode": class_code.upper(),
            "quotaCode": quota_code.upper(),
        }

        payload = _railradar_request(f"/trains/{train_number}/seats", params)
        data = payload.get("data", {})
        calendar = data.get("calendar", [])

        matching_date = next(
            (item for item in calendar if item.get("date") == journey_date),
            None,
        )

        if matching_date is None:
            return {
                "provider": "RailRadar",
                "train_number": train_number,
                "journey_date": journey_date,
                "availability_status": "not_returned_for_requested_date",
                "message": (
                    "RailRadar did not return an availability entry for this exact date. "
                    "No value has been inferred."
                ),
                "provider_meta": payload.get("meta"),
            }

        return {
            "provider": "RailRadar",
            "train_number": data.get("trainNumber", train_number),
            "train_name": data.get("trainName"),
            "source_station": source_station.upper(),
            "destination_station": destination_station.upper(),
            "journey_date": matching_date.get("date"),
            "class_code": data.get("classCode", class_code.upper()),
            "quota_code": data.get("quotaCode", quota_code.upper()),
            "availability_status": matching_date.get("statusCode"),
            "availability_text": matching_date.get("status"),
            "is_available": matching_date.get("isAvailable"),
            "available_seats": matching_date.get("availableSeats"),
            "waitlist_number": matching_date.get("waitlistNumber"),
            "waitlist_type": matching_date.get("waitlistType"),
            "provider_meta": payload.get("meta"),
            "availability_source_notice": (
                "RailRadar documents this seat data as aggregated from external sources; "
                "verify critical availability on official IRCTC channels."
            ),
        }
    except requests.RequestException as exc:
        return {"error": f"RailRadar seat-availability request failed: {exc}"}
    except Exception as exc:
        return {"error": f"Train seat-availability lookup failed: {exc}"}

def get_train_refund_by_pnr(pnr: str) -> Dict[str, Any]:
    try:
        if not pnr.isdigit() or len(pnr) != 10:
            raise ValueError("PNR must contain exactly 10 digits")

        payload = _railradar_request(f"/pnr/{pnr}/refund")
        data = payload.get("data", {})

        return {
            "provider": "RailRadar",
            "pnr": data.get("pnrNumber", pnr),
            "cancellation_status": data.get("cancellationStatus"),
            "refund_amount": data.get("refundAmount"),
            "clerkage_charge": data.get("clerkageCharge"),
            "refund_data_status": (
                "returned_by_provider"
                if data.get("refundAmount") is not None
                else "not_returned_by_provider"
            ),
            "provider_meta": payload.get("meta"),
            "raw_provider_data": data,
        }
    except requests.RequestException as exc:
        return {"error": f"RailRadar refund request failed: {exc}"}
    except Exception as exc:
        return {"error": f"Train refund lookup failed: {exc}"}

# ---------- Factory function (recommended) ----------

def get_railradar_tools() -> Tuple[StructuredTool, StructuredTool, StructuredTool]:
    """
    Create and return the three RailRadar tools.
    Use this function when you want to import the tools in other files.
    """
    train_live_status_tool = StructuredTool.from_function(
        func=get_train_live_status,
        name="get_train_live_status",
        description="Get live status of any train based on the train number.",
        args_schema=TrainLiveStatusInput,
    )

    train_seat_availability_tool = StructuredTool.from_function(
        func=get_train_seat_availability,
        name="get_train_seat_availability",
        description="Get seat availability status for a train on a specific route and date.",
        args_schema=TrainSeatAvailabilityInput,
    )

    train_cancellation_refund_tool = StructuredTool.from_function(
        func=get_train_refund_by_pnr,
        name="get_train_refund_by_pnr",
        description="Get refund status for a cancelled train ticket using its 10-digit PNR.",
        args_schema=TrainRefundInput,
    )

    train_fare_search_tool = StructuredTool.from_function(
    func=search_train_fares,
    name="search_train_fares",
    description=(
        "Search RailCore route-level Indian train fares by train and class for a journey date. "
        "Returns only provider-reported INR fares; it does not book tickets."
    ),
    args_schema=TrainFareSearchInput,
)

    return (
        train_live_status_tool,
        train_seat_availability_tool,
        train_cancellation_refund_tool,
        train_fare_search_tool
    )