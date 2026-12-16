import time
from typing import Dict, Tuple
import requests

# Country -> (ISO 4217 Currency Code, Symbol, Default Home Airport)
COUNTRY_CURRENCY_MAP: Dict[str, Tuple[str, str, str]] = {
    "India": ("INR", "₹", "DEL"),
    "United States": ("USD", "$", "JFK"),
    "United Kingdom": ("GBP", "£", "LHR"),
    "United Arab Emirates": ("AED", "AED ", "DXB"),
    "Singapore": ("SGD", "S$", "SIN"),
    "European Union": ("EUR", "€", "FRA"),
    "Germany": ("EUR", "€", "FRA"),
    "France": ("EUR", "€", "CDG"),
    "Australia": ("AUD", "A$", "SYD"),
    "Canada": ("CAD", "C$", "YYZ"),
    "Japan": ("JPY", "¥", "HND"),
    "Thailand": ("THB", "฿", "BKK"),
    "Malaysia": ("MYR", "RM ", "KUL"),
    "Saudi Arabia": ("SAR", "SAR ", "RUH"),
}

FALLBACK_RATES_FROM_INR: Dict[str, float] = {
    "INR": 1.0,
    "USD": 0.0118,
    "GBP": 0.0093,
    "AED": 0.0433,
    "SGD": 0.0158,
    "EUR": 0.0109,
    "AUD": 0.0182,
    "CAD": 0.0165,
    "JPY": 1.81,
    "THB": 0.405,
    "MYR": 0.052,
    "SAR": 0.0442,
}

_fx_cache: Dict[str, object] = {"fetched_at": 0.0, "rates": FALLBACK_RATES_FROM_INR.copy()}


def get_currency_meta(country: str) -> dict:
    clean = (country or "India").strip()
    code, symbol, hub = COUNTRY_CURRENCY_MAP.get(clean, ("USD", "$", "JFK"))
    return {
        "country": clean if clean in COUNTRY_CURRENCY_MAP else "India",
        "currency": code,
        "symbol": symbol,
        "default_hub": hub,
    }


def get_inr_fx_rates() -> Dict[str, float]:
    now = time.time()
    if now - float(_fx_cache["fetched_at"]) < 43200 and _fx_cache["rates"]:
        return _fx_cache["rates"]  # type: ignore

    try:
        resp = requests.get("https://open.er-api.com/v6/latest/INR", timeout=5)
        if resp.ok:
            data = resp.json()
            if data.get("result") == "success" and isinstance(data.get("rates"), dict):
                _fx_cache["rates"] = data["rates"]
                _fx_cache["fetched_at"] = now
                return data["rates"]
    except Exception as err:
        print(f"[FX] Using fallback INR rates: {err}")

    return _fx_cache["rates"]  # type: ignore


def convert_from_inr(amount_inr: float, target_currency: str) -> float:
    code = (target_currency or "INR").upper()
    if code == "INR":
        return round(float(amount_inr), 2)
    rates = get_inr_fx_rates()
    rate = float(rates.get(code) or FALLBACK_RATES_FROM_INR.get(code, 0.0118))
    converted = float(amount_inr) * rate
    return round(converted) if code in ("JPY", "KRW", "INR") else round(converted, 2)